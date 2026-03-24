"""
Module 08 -- Browser Agent Example
====================================

This example demonstrates an agent that uses Amazon Bedrock AgentCore's
Browser tool to navigate a website and extract structured information.

The agent:
1. Opens a managed Chromium session via AgentCore Browser
2. Navigates to a target website
3. Extracts information from the page (titles, text, links)
4. Takes a screenshot for visual verification
5. Optionally demonstrates form interaction

Prerequisites:
    pip install bedrock-agentcore boto3 playwright nest-asyncio
    playwright install chromium

    IAM permissions required:
    - bedrock-agentcore:CreateBrowser
    - bedrock-agentcore:StartBrowserSession
    - bedrock-agentcore:InvokeBrowser
    - bedrock-agentcore:StopBrowserSession

Usage:
    # Basic website extraction
    python browser_agent.py

    # With Live View enabled
    python browser_agent.py --live-view

    # With session recording (requires custom browser setup)
    python browser_agent.py --record
"""

import asyncio
import json
import os
import sys
from datetime import datetime

from playwright.async_api import async_playwright, Page
from bedrock_agentcore.tools.browser_client import browser_session

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

AWS_REGION = os.environ.get("AWS_REGION", "us-west-2")
TARGET_URL = "https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html"
SCREENSHOT_DIR = "/tmp/browser_screenshots"


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


async def extract_page_info(page: Page) -> dict:
    """Extract structured information from the current page.

    Args:
        page: Playwright Page object.

    Returns:
        Dictionary containing extracted page information.
    """
    title = await page.title()
    url = page.url

    # Extract the main heading
    heading = await page.evaluate("""
        () => {
            const h1 = document.querySelector('h1');
            return h1 ? h1.textContent.trim() : 'No H1 found';
        }
    """)

    # Extract all H2 section headings
    sections = await page.evaluate("""
        () => {
            const headings = document.querySelectorAll('h2');
            return Array.from(headings).map(h => h.textContent.trim());
        }
    """)

    # Extract all links with their text and URLs
    links = await page.evaluate("""
        () => {
            const anchors = document.querySelectorAll('a[href]');
            return Array.from(anchors)
                .slice(0, 20)
                .map(a => ({
                    text: a.textContent.trim(),
                    href: a.href
                }))
                .filter(l => l.text.length > 0);
        }
    """)

    # Extract the first few paragraphs of content
    paragraphs = await page.evaluate("""
        () => {
            const paras = document.querySelectorAll('p');
            return Array.from(paras)
                .slice(0, 5)
                .map(p => p.textContent.trim())
                .filter(t => t.length > 20);
        }
    """)

    return {
        "title": title,
        "url": url,
        "main_heading": heading,
        "sections": sections,
        "links": links[:10],
        "content_preview": paragraphs,
        "extracted_at": datetime.utcnow().isoformat(),
    }


async def take_screenshot(page: Page, name: str) -> str:
    """Take a screenshot and save it to disk.

    Args:
        page: Playwright Page object.
        name: Screenshot filename (without extension).

    Returns:
        File path of the saved screenshot.
    """
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    filepath = os.path.join(SCREENSHOT_DIR, f"{name}.png")

    await page.screenshot(path=filepath, full_page=False)
    print(f"  Screenshot saved: {filepath}")
    return filepath


# ---------------------------------------------------------------------------
# Basic browser navigation and extraction
# ---------------------------------------------------------------------------


async def run_basic_extraction():
    """Navigate to a website, extract information, and take a screenshot.

    This demonstrates the core Browser workflow:
    1. Create a browser session via AgentCore
    2. Connect Playwright over CDP
    3. Navigate and interact with the page
    4. Extract structured data
    5. Clean up
    """
    print("=" * 70)
    print("BROWSER AGENT -- Website Extraction Demo")
    print("=" * 70)

    with browser_session(AWS_REGION) as client:
        # Get the WebSocket URL and authentication headers for CDP
        ws_url, headers = client.generate_ws_headers()

        print(f"\n[1] Browser session created")
        print(f"    WebSocket URL: {ws_url[:80]}...")

        async with async_playwright() as pw:
            # Connect to the remote managed Chromium via CDP
            browser = await pw.chromium.connect_over_cdp(
                ws_url, headers=headers
            )

            # Get the default context and page
            context = browser.contexts[0]
            page = context.pages[0]

            try:
                # Navigate to target URL
                print(f"\n[2] Navigating to: {TARGET_URL}")
                await page.goto(TARGET_URL, wait_until="networkidle")
                print(f"    Page loaded: {await page.title()}")

                # Take a screenshot of the landing state
                print("\n[3] Taking screenshot...")
                await take_screenshot(page, "01_landing_page")

                # Extract structured information
                print("\n[4] Extracting page information...")
                info = await extract_page_info(page)

                print(f"\n    Title: {info['title']}")
                print(f"    Main heading: {info['main_heading']}")
                print(f"    Sections found: {len(info['sections'])}")
                for section in info["sections"][:5]:
                    print(f"      - {section}")
                print(f"    Links found: {len(info['links'])}")
                print(f"    Content paragraphs: {len(info['content_preview'])}")

                # Demonstrate clicking a link (navigate to a section)
                print("\n[5] Demonstrating navigation...")
                nav_links = await page.query_selector_all("nav a, aside a")
                if nav_links:
                    first_nav = nav_links[0]
                    nav_text = await first_nav.text_content()
                    print(f"    Clicking navigation link: '{nav_text.strip()}'")
                    await first_nav.click()
                    await page.wait_for_load_state("networkidle")
                    print(f"    New URL: {page.url}")
                    await take_screenshot(page, "02_after_navigation")
                else:
                    print("    No navigation links found to click.")

                # Save extracted data to JSON
                output_path = os.path.join(SCREENSHOT_DIR, "extracted_data.json")
                os.makedirs(SCREENSHOT_DIR, exist_ok=True)
                with open(output_path, "w") as f:
                    json.dump(info, f, indent=2)
                print(f"\n[6] Extracted data saved to: {output_path}")

            finally:
                await page.close()
                await browser.close()

    print("\n" + "=" * 70)
    print("Extraction complete.")
    print("=" * 70)


# ---------------------------------------------------------------------------
# Browser with Live View
# ---------------------------------------------------------------------------


async def run_with_live_view():
    """Run browser automation with Live View enabled.

    Live View opens a local web server that streams the browser session
    in real time, allowing a human to watch (and optionally interact
    with) the browser as the agent controls it.
    """
    from browser_viewer import BrowserViewerServer

    print("=" * 70)
    print("BROWSER AGENT -- Live View Demo")
    print("=" * 70)

    with browser_session(AWS_REGION) as client:
        ws_url, headers = client.generate_ws_headers()

        # Start the Live View server
        viewer = BrowserViewerServer(client, port=8005)
        viewer_url = viewer.start(open_browser=True)
        print(f"\n[Live View] Watching at: {viewer_url}")
        print("    Open this URL in your browser to watch the agent.\n")

        async with async_playwright() as pw:
            browser = await pw.chromium.connect_over_cdp(
                ws_url, headers=headers
            )
            context = browser.contexts[0]
            page = context.pages[0]

            try:
                # Navigate with pauses so the human can observe
                print("[Agent] Navigating to AWS documentation...")
                await page.goto(TARGET_URL, wait_until="networkidle")
                await asyncio.sleep(3)  # Pause for human observation

                print("[Agent] Scrolling down the page...")
                await page.evaluate("window.scrollBy(0, 500)")
                await asyncio.sleep(2)

                print("[Agent] Extracting page title...")
                title = await page.title()
                print(f"[Agent] Page title: {title}")

                print("[Agent] Taking screenshot...")
                await take_screenshot(page, "live_view_screenshot")

                # Keep the session alive for observation
                print("\n[Live View] Session will stay open for 60 seconds.")
                print("    Watch the browser in real time at the Live View URL.")
                await asyncio.sleep(60)

            finally:
                await page.close()
                await browser.close()

    print("\nLive View demo complete.")


# ---------------------------------------------------------------------------
# Browser with session recording
# ---------------------------------------------------------------------------


async def run_with_recording():
    """Run browser automation with session recording.

    Session recording requires a custom browser with recording enabled.
    All DOM changes, user actions, console logs, and network events
    are captured and stored in S3 for later replay.

    Note: You must first create a custom browser with recording enabled.
    See the README for details on setting up a recording-enabled browser.
    """
    import boto3
    import uuid

    print("=" * 70)
    print("BROWSER AGENT -- Session Recording Demo")
    print("=" * 70)

    # Step 1: Create a custom browser with recording enabled
    control_client = boto3.client(
        "bedrock-agentcore-control", region_name=AWS_REGION
    )

    recording_bucket = os.environ.get(
        "RECORDING_BUCKET", "my-browser-recordings"
    )
    execution_role = os.environ.get(
        "BROWSER_ROLE_ARN",
        "arn:aws:iam::123456789012:role/AgentCoreBrowserRecordingRole",
    )

    print(f"\n[1] Creating recording-enabled browser...")
    print(f"    Recording bucket: {recording_bucket}")

    try:
        response = control_client.create_browser(
            name=f"recording-browser-{uuid.uuid4().hex[:8]}",
            description="Browser with session recording for demo",
            networkConfiguration={"networkMode": "PUBLIC"},
            executionRoleArn=execution_role,
            clientToken=str(uuid.uuid4()),
            recording={
                "enabled": True,
                "s3Location": {
                    "bucket": recording_bucket,
                    "prefix": "demo-recordings",
                },
            },
        )

        browser_id = response.get("browserId") or response.get(
            "browserIdentifier"
        )
        print(f"    Browser created: {browser_id}")

    except Exception as e:
        print(f"    Error creating browser: {e}")
        print(
            "    Make sure you have the correct IAM role and S3 bucket set up."
        )
        print("    Set RECORDING_BUCKET and BROWSER_ROLE_ARN environment vars.")
        return

    # Step 2: Start a session and automate
    print(f"\n[2] Starting browser session with recording...")

    with browser_session(AWS_REGION) as client:
        ws_url, headers = client.generate_ws_headers()

        async with async_playwright() as pw:
            browser = await pw.chromium.connect_over_cdp(
                ws_url, headers=headers
            )
            context = browser.contexts[0]
            page = context.pages[0]

            try:
                print("[3] Navigating and performing actions (all recorded)...")

                await page.goto("https://aws.amazon.com/bedrock/agentcore/")
                print(f"    Loaded: {await page.title()}")
                await asyncio.sleep(2)

                await page.evaluate("window.scrollBy(0, 800)")
                print("    Scrolled down")
                await asyncio.sleep(1)

                await take_screenshot(page, "recording_screenshot")

                print("\n[4] Session recorded. Check S3 for replay data:")
                print(
                    f"    s3://{recording_bucket}/demo-recordings/"
                )
                print(
                    "    View recordings in the AgentCore console under"
                    " Browser > Sessions > Select session > View recording"
                )

            finally:
                await page.close()
                await browser.close()

    print("\nRecording demo complete.")


# ---------------------------------------------------------------------------
# Form interaction example
# ---------------------------------------------------------------------------


async def run_form_interaction():
    """Demonstrate filling out a form on a website.

    This example navigates to a search page, fills in a search query,
    and extracts the results. This pattern applies to any web form:
    login pages, data entry forms, search interfaces, etc.
    """
    print("=" * 70)
    print("BROWSER AGENT -- Form Interaction Demo")
    print("=" * 70)

    with browser_session(AWS_REGION) as client:
        ws_url, headers = client.generate_ws_headers()

        async with async_playwright() as pw:
            browser = await pw.chromium.connect_over_cdp(
                ws_url, headers=headers
            )
            context = browser.contexts[0]
            page = context.pages[0]

            try:
                # Navigate to a search page
                print("\n[1] Navigating to AWS documentation search...")
                await page.goto(
                    "https://docs.aws.amazon.com/search/doc-search.html"
                    "?searchPath=documentation&searchQuery=bedrock+agentcore",
                    wait_until="networkidle",
                )

                # Wait for the page to fully load
                await asyncio.sleep(3)
                print(f"    Page loaded: {await page.title()}")

                # Take a screenshot of the search results
                print("\n[2] Taking screenshot of search results...")
                await take_screenshot(page, "search_results")

                # Extract search result titles and links
                print("\n[3] Extracting search results...")
                results = await page.evaluate("""
                    () => {
                        const items = document.querySelectorAll(
                            '.search-result, .result-item, [class*="result"]'
                        );
                        return Array.from(items)
                            .slice(0, 10)
                            .map(item => {
                                const link = item.querySelector('a');
                                const title = item.querySelector(
                                    'h2, h3, .title, [class*="title"]'
                                );
                                return {
                                    title: title
                                        ? title.textContent.trim()
                                        : 'No title',
                                    url: link ? link.href : 'No URL',
                                };
                            });
                    }
                """)

                if results:
                    print(f"    Found {len(results)} results:")
                    for i, r in enumerate(results, 1):
                        print(f"      {i}. {r['title']}")
                        print(f"         {r['url']}")
                else:
                    print("    No structured results found.")
                    print("    (The page may use dynamic rendering.)")

                # Demonstrate typing into an input field
                print("\n[4] Demonstrating form input...")
                search_input = await page.query_selector(
                    'input[type="search"], input[type="text"], input[name*="search"]'
                )
                if search_input:
                    await search_input.fill("")
                    await search_input.type(
                        "AgentCore Code Interpreter", delay=50
                    )
                    print("    Typed 'AgentCore Code Interpreter' into search.")
                    await take_screenshot(page, "search_typed")
                else:
                    print("    No search input found on this page.")

            finally:
                await page.close()
                await browser.close()

    print("\nForm interaction demo complete.")


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


async def main():
    """Run the selected demo based on command-line arguments."""
    if "--live-view" in sys.argv:
        await run_with_live_view()
    elif "--record" in sys.argv:
        await run_with_recording()
    elif "--form" in sys.argv:
        await run_form_interaction()
    else:
        await run_basic_extraction()


if __name__ == "__main__":
    asyncio.run(main())
