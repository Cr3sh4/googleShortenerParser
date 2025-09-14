#!/usr/bin/env python3

import argparse
import asyncio
import random
import signal
import time
from collections import deque
from datetime import timedelta
from typing import Optional
from urllib.parse import urlparse

import aiohttp
from bs4 import BeautifulSoup
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table


DEFAULT_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
DEFAULT_RPS = 1000
DEFAULT_SIZE = 17
DEFAULT_BASE = "https://google.com/share.google?q="
OUTPUT_FILE = "output.log"
REQUEST_TIMEOUT = 5
RPS_WINDOW_SECONDS = 5

console = Console(force_terminal=True)


# Utils
def rand_str(chars: str, size: int) -> str:
    return "".join(random.choice(chars) for _ in range(size))


def extract_first_href(html: str) -> Optional[str]:
    # extract first href from html
    try:
        soup = BeautifulSoup(html, "html.parser")
        a = soup.find("a", href=True)
        return a["href"] if a else None
    except Exception:
        return None


# Main logic
class Runner:
    def __init__(self, chars: str, target_rps: int, size: int, base_url: str, out_file: str):
        self.chars = chars
        self.target_rps = target_rps
        self.size = size
        self.base_url = base_url
        self.out_file = out_file

        self.step = 0
        self.start_ts = time.time()
        self.total_sent = 0
        self.total_found = 0

        self._completed = deque()

        # async queue for writing
        self._write_q: asyncio.Queue = asyncio.Queue()

        self._stop = asyncio.Event()
        self._session = None

    def stop(self):
        self._stop.set()

    def elapsed(self) -> float:
        return time.time() - self.start_ts

    def avg_rps(self) -> float:
        elapsed = self.elapsed()
        return self.total_sent / elapsed if elapsed > 0 else 0.0

    def live_rps(self) -> float:
        # calculate live rps
        now = time.time()
        cutoff = now - RPS_WINDOW_SECONDS
        while self._completed and self._completed[0] < cutoff:
            self._completed.popleft()
        return len(self._completed) / RPS_WINDOW_SECONDS

    # output.log writer
    async def _writer(self):
        # write to file from async queue
        loop = asyncio.get_running_loop()
        while not (self._stop.is_set() and self._write_q.empty()):
            try:
                line = await asyncio.wait_for(self._write_q.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            await loop.run_in_executor(None, self._sync_append_line, line)
            self._write_q.task_done()

    def _sync_append_line(self, line: str):
        with open(self.out_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()

    # HTTP requests
    async def _single_request(self, session: aiohttp.ClientSession, url: str, step_id: int):
        # execute single request and return (step_id, url, found_href_or_None)
        try:
            async with session.get(url, timeout=REQUEST_TIMEOUT) as resp:
                text = await resp.text()
                href = extract_first_href(text)
                return step_id, url, href
        except Exception:
            return step_id, url, None
        finally:
            self._completed.append(time.time())

    async def _handle_request(self, session: aiohttp.ClientSession, url: str, step_id: int):
        # handle requests with validation
        step, requested, found = await self._single_request(session, url, step_id)

        if not found:
            return

        # validate href
        try:
            parsed = urlparse(found)
            hostname = (parsed.hostname or "").lower()
        except Exception:
            hostname = ""

        if "google" in hostname:
            return

        # save valid href
        self.total_found += 1
        line = f"{step} | original refer ({requested}) | {found}"
        await self._write_q.put(line)


    async def _producer(self):
        # send requests with target rps
        conn = aiohttp.TCPConnector(limit=0)
        async with aiohttp.ClientSession(connector=conn) as session:
            self._session = session
            interval = 1.0 / self.target_rps if self.target_rps > 0 else 0.0

            while not self._stop.is_set():
                self.step += 1
                token = rand_str(self.chars, self.size)
                req_url = f"{self.base_url}{token}"
                # fire task
                asyncio.create_task(self._handle_request(session, req_url, self.step))
                self.total_sent += 1

                if interval > 0:
                    await asyncio.sleep(interval)
                else:
                    await asyncio.sleep(0)

    # Console UI
    def render_panel(self) -> Panel:
        table = Table.grid(expand=True)
        table.add_column(justify="left", ratio=1)
        table.add_column(justify="right")

        table.add_row("Elapsed", str(timedelta(seconds=int(self.elapsed()))))
        table.add_row("Target RPS", f"{self.target_rps:,} req/s")
        table.add_row("Live RPS (sliding)", f"{self.live_rps():.1f} req/s")
        table.add_row("Avg RPS", f"{self.avg_rps():.1f} req/s")
        table.add_row("Total sent", f"{self.total_sent:,}")
        table.add_row("Found", f"{self.total_found:,}")
        table.add_row("Step", f"{self.step:,}")

        panel = Panel(table, title="Bruteforce (save only valid hrefs)", subtitle="Ctrl+C to stop", padding=(1, 2))
        return panel

    async def run(self):
        writer_task = asyncio.create_task(self._writer())
        producer_task = asyncio.create_task(self._producer())

        with Live(self.render_panel(), refresh_per_second=6, console=console) as live:
            try:
                while not self._stop.is_set():
                    live.update(self.render_panel())
                    await asyncio.sleep(0.2)
            except asyncio.CancelledError:
                pass
            finally:
                # On stop logic
                self._stop.set()
                await asyncio.sleep(0.2)
                await self._write_q.join()
                if not producer_task.done():
                    producer_task.cancel()
                if not writer_task.done():
                    writer_task.cancel()


def parse_args():
    p = argparse.ArgumentParser(description="Bruteforce: only save valid hrefs (skip share.google/error).")
    p.add_argument("--chars", default=DEFAULT_CHARS, help="Alphabet to use")
    p.add_argument("--rps", type=int, default=DEFAULT_RPS, help="Target requests per second")
    p.add_argument("--size", type=int, default=DEFAULT_SIZE, help="Length of generated token")
    p.add_argument("--base", default=DEFAULT_BASE, help="Base URL (before q=)")
    p.add_argument("--out", default=OUTPUT_FILE, help="Output file for valid links")
    return p.parse_args()


def main():
    args = parse_args()
    runner = Runner(chars=args.chars, target_rps=args.rps, size=args.size, base_url=args.base, out_file=args.out)

    def _on_sig(sig_num, frame):
        console.print(f"\n[bold yellow]Signal {sig_num} received — shutting down...[/bold yellow]")
        runner.stop()

    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, _on_sig)

    console.print(f"[green]Starting. Target: {args.rps} req/s | size={args.size} | base={args.base}[/green]")
    try:
        asyncio.run(runner.run())
    except KeyboardInterrupt:
        runner.stop()
        console.print("[red]Interrupted by user[/red]")
    finally:
        console.print("[magenta]Stopped. Final stats:[/magenta]")
        console.print(f"Total sent: {runner.total_sent:,}")
        console.print(f"Found : {runner.total_found:,}")
        console.print(f"Elapsed: {str(timedelta(seconds=int(runner.elapsed())))}")


if __name__ == "__main__":
    main()
