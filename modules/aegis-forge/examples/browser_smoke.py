"""Optional local Playwright acceptance; synthetic page only, no external site."""
import shutil
from playwright.sync_api import sync_playwright

with sync_playwright() as playwright:
    executable = shutil.which('chromium')
    # Require the native Chromium sandbox. Do not change host controls on failure.
    browser = playwright.chromium.launch(executable_path=executable, headless=True, chromium_sandbox=True)
    try:
        page = browser.new_page()
        page.route('**/*', lambda route: route.abort())
        page.set_content('<button onclick="this.textContent=\'Done\'">Synthetic task</button>')
        page.get_by_role('button', name='Synthetic task').click()
        assert page.get_by_role('button', name='Done').count() == 1
    finally:
        browser.close()
