# Google Shortener Link Scraper

This Python script is designed to discover external links by brute-forcing Google shortener URLs. It generates random tokens, sends requests to Google's share URLs, and extracts valid external links from the responses. The script filters out Google's own domains and saves only the relevant external URLs to an output file.

## Features

- High-performance asynchronous HTTP requests using aiohttp
- Real-time console dashboard showing request statistics
- Configurable request rate (requests per second)
- Filtering of Google domains to extract only external links
- Concurrent file writing for optimal performance

## Installation

1. Clone this repository:
   ```bash
   git clone https://github.com/Cr3sh4/googleShortenerParser.git
   cd googleShortenerParser
   ```

2. Create a virtual environment (optional but recommended):
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the script with default settings:
```bash
python main.py
```

### Command-line Options

- `--chars`: Alphabet to use for generating tokens (default: alphanumeric)
- `--rps`: Target requests per second (default: 1000)
- `--size`: Length of generated token (default: 17)
- `--base`: Base URL before the query parameter (default: "https://google.com/share.google?q=")
- `--out`: Output file for valid links (default: "output.log")

### Examples

Run with custom request rate:
```bash
python main.py --rps 500
```

Run with custom token length:
```bash
python main.py --size 10
```

Run with custom base URL and output file:
```bash
python main.py --base "https://example.com/ref?q=" --out "results.txt"
```

## Modifying for Other Links

To adapt this script for scraping other types of links:

1. **Change the Base URL**: Use the `--base` parameter to specify a different base URL pattern.

2. **Modify the Link Extraction Logic**: Edit the `extract_first_href` function in `main.py` to change how links are extracted from HTML responses.

3. **Adjust Validation Rules**: Modify the validation logic in `_handle_request` method to change how valid links are identified. The current implementation filters out any URLs containing "google" in the hostname.

4. **Customize Filtering**: Update the validation section to filter based on different domain patterns or URL structures relevant to your use case.

## How It Works

1. The script generates random tokens using the specified character set.
2. It constructs URLs by appending these tokens to a base URL.
3. Asynchronous HTTP GET requests are sent to these URLs.
4. For each response, the script extracts the first hyperlink found.
5. It validates the link by ensuring it's not a Google domain.
6. Valid external links are saved to the output file.
7. Real-time statistics are displayed in the console.

## Notes

- The script is designed for high-performance operation and can send thousands of requests per second.
- Use responsibly and ensure compliance with the target website's terms of service.
- The default settings are optimized for Google shrtener links but can be easily adapted for other use cases.
- Results are saved in real-time to prevent data loss during long-running operations.

## Requirements

- Python 3.7+
- Dependencies listed in `requirements.txt`
