import json
import time
from pathlib import Path
from urllib.parse import urlparse

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
except ImportError:  # pragma: no cover - handled gracefully when playwright is absent
    sync_playwright = None
    PlaywrightTimeoutError = TimeoutError

from tools.interaction_tester import (
    inspect_interactions,
    test_demo_interactions
)
from tools.url_safety import (
    get_url_safety_mode,
    install_browser_isolation,
    validate_target_url,
)


SCREENSHOT_DIR = Path("reports/screenshots")
PAGE_TIMEOUT = 30000


def validate_website_url(url: str) -> bool:
    """Validate URL against active safety mode (localhost_only or isolated_public)."""
    ok, _ = validate_target_url(url, mode=get_url_safety_mode(), resolve_dns=False)
    return ok


def evaluate_website(url: str) -> str:
    """Evaluate a website on desktop and mobile viewports."""

    safety_mode = get_url_safety_mode()
    url_ok, url_reason = validate_target_url(url, mode=safety_mode)
    if not url_ok:
        return json.dumps({
            "status": "error",
            "message": f"Blocked unsafe URL ({safety_mode}): {url_reason}"
        }, indent=2)

    if sync_playwright is None:
        return json.dumps({
            "status": "error",
            "message": "Playwright is not installed."
        }, indent=2)

    results = {
        "status": "success",
        "url": url,
        "safety_mode": safety_mode,
        "desktop": {},
        "mobile": {},
        "javascript_errors": [],
        "api_failures": [],
        "broken_links": [],
        "auth_flow_detected": False,
        "screenshots": {}
    }

    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)

            try:
                # DESKTOP TEST
                desktop_context = browser.new_context(
                    viewport={"width": 1366, "height": 768},
                    accept_downloads=False,
                )
                install_browser_isolation(desktop_context, mode=safety_mode)
                desktop_page = desktop_context.new_page()

                desktop_page.on(
                    "pageerror",
                    lambda error: results["javascript_errors"].append(
                        str(error)
                    )
                )
                desktop_page.on(
                    "response",
                    lambda resp: results["api_failures"].append({
                        "url": resp.url,
                        "status": resp.status,
                    }) if resp.status >= 400 and len(results["api_failures"]) < 20 else None
                )
                desktop_page.on(
                    "requestfailed",
                    lambda req: results["api_failures"].append({
                        "url": req.url,
                        "status": "request_failed",
                        "failure": str(req.failure),
                    }) if len(results["api_failures"]) < 20 else None
                )

                start_time = time.time()

                try:
                    response = desktop_page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=PAGE_TIMEOUT
                    )

                    content = desktop_page.locator("body").inner_text(
                        timeout=10000
                    )

                    interaction_data = inspect_interactions(
                        desktop_page,
                        url
                    )
                    results["interactions"] = json.loads(interaction_data)

                    results["desktop"] = {
                        "page_loaded": bool(
                            response and response.status < 400
                        ),
                        "http_response": (
                            response.status if response else None
                        ),
                        "page_title": desktop_page.title(),
                        "content_length": len(content.strip()),
                        "load_time_ms": round(
                            (time.time() - start_time) * 1000
                        )
                    }

                    desktop_path = (
                        SCREENSHOT_DIR / "desktop.png"
                    ).resolve()

                    desktop_page.screenshot(
                        path=str(desktop_path),
                        full_page=True
                    )

                    results["screenshots"]["desktop"] = str(
                        desktop_path
                    )

                    # Detect authentication flow indicators
                    results["auth_flow_detected"] = bool(
                        desktop_page.locator("input[type='password'], form[action*='login'], a[href*='login']").count() > 0
                    )

                    # Check up to 8 internal links for broken HTTP status
                    internal_links = results["interactions"].get("internal_links", [])[:8]
                    for link_url in internal_links:
                        ok_link, _ = validate_target_url(link_url, mode=safety_mode, resolve_dns=False)
                        if not ok_link:
                            continue
                        try:
                            link_resp = desktop_context.request.get(link_url, timeout=5000)
                            if link_resp.status >= 400:
                                results["broken_links"].append({"url": link_url, "status": link_resp.status})
                        except Exception as link_exc:
                            results["broken_links"].append({"url": link_url, "error": str(link_exc)})

                    # Run controlled interaction tests on our local demo only
                    demo_test_data = test_demo_interactions(desktop_page)
                    results["interaction_tests"] = json.loads(demo_test_data)

                except PlaywrightTimeoutError:
                    results["desktop"]["error"] = "Desktop loading timed out."

                finally:
                    desktop_context.close()

                # MOBILE TEST
                mobile_context = browser.new_context(
                    viewport={"width": 390, "height": 844},
                    device_scale_factor=1,
                    is_mobile=True,
                    has_touch=True
                )

                mobile_page = mobile_context.new_page()

                mobile_page.on(
                    "pageerror",
                    lambda error: results["javascript_errors"].append(
                        str(error)
                    )
                )

                mobile_start_time = time.time()

                try:
                    mobile_response = mobile_page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=PAGE_TIMEOUT
                    )

                    mobile_content = mobile_page.locator(
                        "body"
                    ).inner_text(timeout=10000)

                    overflow = mobile_page.evaluate(
                        """
                        () => ({
                            documentWidth: document.documentElement.scrollWidth,
                            viewportWidth: window.innerWidth,
                            hasHorizontalOverflow:
                                document.documentElement.scrollWidth >
                                window.innerWidth
                        })
                        """
                    )

                    results["mobile"] = {
                        "page_loaded": bool(
                            mobile_response
                            and mobile_response.status < 400
                        ),
                        "http_response": (
                            mobile_response.status
                            if mobile_response else None
                        ),
                        "load_time_ms": round(
                            (time.time() - mobile_start_time) * 1000
                        ),
                        "content_length": len(
                            mobile_content.strip()
                        ),
                        "horizontal_overflow": overflow[
                            "hasHorizontalOverflow"
                        ],
                        "document_width": overflow["documentWidth"],
                        "viewport_width": overflow["viewportWidth"]
                    }

                    mobile_path = (
                        SCREENSHOT_DIR / "mobile.png"
                    ).resolve()

                    mobile_page.screenshot(
                        path=str(mobile_path),
                        full_page=True
                    )

                    results["screenshots"]["mobile"] = str(
                        mobile_path
                    )

                except PlaywrightTimeoutError:
                    results["mobile"]["error"] = "Mobile loading timed out."

                finally:
                    mobile_context.close()

                results["tests"] = {
                    "desktop_loaded": results["desktop"].get(
                        "page_loaded", False
                    ),
                    "mobile_loaded": results["mobile"].get(
                        "page_loaded", False
                    ),
                    "mobile_horizontal_overflow": results["mobile"].get(
                        "horizontal_overflow", None
                    ),
                    "javascript_error_count": len(
                        results["javascript_errors"]
                    )
                }

            finally:
                browser.close()

    except Exception as error:
        results["status"] = "error"
        results["message"] = str(error)

    return json.dumps(results, indent=2)
