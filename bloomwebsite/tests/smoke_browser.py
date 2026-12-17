"""Browser smoke test with deterministic API fixtures, run from bloomwebsite."""
import os
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:5182"
server = subprocess.Popen(["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5182", "--strictPort"])
plant = {"id": 1, "name": "Базилик", "species": "Базилик", "name_original": "Базилик",
         "species_original": "Базилик", "planted_at": "2025-01-01", "ai_normalized": True,
         "created_at": "2025-01-01T10:00:00Z", "photo_url": "/uploads/plants/test.jpg"}
care = {"id": 1, "plant_id": 1, "for_date": "2025-01-01", "created_at": "2025-01-01T10:00:00Z",
        "growth_stage": "Рост", "air_temp_min_c": 22, "air_temp_max_c": 26,
        "air_humidity_min_pct": 50, "air_humidity_max_pct": 70, "soil_moisture_min_pct": 40,
        "soil_moisture_max_pct": 60, "soil_temp_min_c": 18, "soil_temp_max_c": 22,
        "light_lux_min": 7000, "light_lux_max": 11000, "notes": "Умеренный полив."}
requests = []
def fixture(route):
    req = route.request
    path = req.url.split(":8000", 1)[-1].split("?")[0]
    requests.append(path)
    if path == "/uploads/plants/test.jpg":
        route.fulfill(path="src/assets/login-background-phone.jpg", content_type="image/jpeg")
        return
    data = {"status": "ok"}
    if path == "/auth/me": data = {"id": 1, "username": "садовод", "created_at": "2025-01-01T10:00:00Z"}
    elif path in ["/auth/login", "/auth/register"]: data = {"access_token": "test-token", "token_type": "bearer"}
    elif path == "/plants": data = [plant]
    elif path == "/plants/1/photo": data = plant
    elif path == "/plants/1/care": data = care
    elif path in ["/notifications", "/plants/1/sensors/history", "/plants/1/commands", "/plants/1/chat"]: data = []
    elif path == "/notifications/unread-count": data = {"unread": 0}
    route.fulfill(json=data, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "*"})

def no_horizontal_scroll(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("[...document.querySelectorAll('.main__scroll,.reg')].every(e=>e.scrollWidth<=e.clientWidth+1)")

try:
    time.sleep(2)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"), args=["--no-sandbox"])
        for width, height in [(320, 568), (390, 844), (1280, 800)]:
            context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**:8000/**", fixture)
            page.add_init_script("""localStorage.setItem('greenhouse_token','test-token'); localStorage.setItem('greenhouse_user', JSON.stringify({username:'садовод'}));""")
            page.goto(BASE)
            expect(page.get_by_role("button", name="Открыть растение Базилик")).to_be_visible(timeout=10000)
            expect(page.locator(".plant__img")).to_be_visible()
            page.wait_for_function("document.querySelector('.plant__img')?.naturalWidth > 0")
            expect(page.locator(".plant input[type=file]")).to_have_count(1)
            with page.expect_response(lambda r: "/plants/1/photo" in r.url and r.request.method == "POST"):
                page.locator(".plant input[type=file]").set_input_files("src/assets/login-background-phone.jpg")
            expect(page.get_by_text("Фото в разработке", exact=True)).to_have_count(0)
            page.get_by_role("button", name="Открыть растение Базилик").click()
            expect(page.locator(".pd__updated")).to_contain_text("расчётные значения")
            expect(page.locator(".pd__row-value").nth(2)).to_have_text("24°C")
            expect(page.locator(".pd__row-value").nth(5)).to_have_text("75%")
            expect(page.locator(".pd__row-value").nth(6)).to_have_text("0л/мин")
            expect(page.locator(".pd__updated")).to_contain_text("Обновлено")
            assert "sensors/latest" not in " ".join(requests)
            expected = page.evaluate("new Date(performance.timeOrigin - 180000).toLocaleTimeString('ru-RU', {hour:'2-digit', minute:'2-digit'})")
            expect(page.locator(".pd__updated")).to_contain_text(expected)
            expect(page.locator(".pd__img")).to_be_visible()
            expect(page.locator(".pd__photo input[type=file]")).to_have_count(1)
            expect(page.get_by_text("Фото в разработке", exact=True)).to_have_count(0)
            assert page.locator(".main").evaluate("el=>getComputedStyle(el).backgroundColor") == "rgb(0, 0, 0)"
            page.wait_for_timeout(400)
            if width == 390 and os.environ.get("SMOKE_SCREENSHOTS"):
                page.screenshot(path=str(Path("../../smoke-mobile.png")), full_page=False)
            if width == 1280 and os.environ.get("SMOKE_SCREENSHOTS"):
                page.screenshot(path=str(Path("../../smoke-desktop.png")), full_page=False)
            page.get_by_role("button", name="История").click()
            page.get_by_role("tab", name="Фото").click()
            expect(page.get_by_text("Раздел фото в разработке")).to_be_visible()
            page.get_by_role("button", name="Управление оранжереей").click()
            expect(page.get_by_text("Раздел в разработке", exact=True)).to_be_visible()
            if width >= 390: no_horizontal_scroll(page)
            page.get_by_role("button", name="Назад", exact=True).click()
            expect(page.locator(".pd__name")).to_have_text("Базилик")
            page.get_by_role("button", name="Настройки").click()
            expect(page.get_by_role("heading", name="Настройки")).to_be_visible()
            page.get_by_role("button", name="Профиль").click()
            assert not errors, errors
            context.close()
            print(f"PASS dashboard {width}×{height}")
        for width,height in [(320,568),(390,844),(1280,800)]:
            context = browser.new_context(viewport={"width":width,"height":height}, service_workers="block")
            page = context.new_page()
            page.route("**:8000/**", fixture)
            page.goto(BASE)
            page.get_by_role("button", name="Продолжить").click(timeout=15000)
            expect(page.get_by_role("heading", name="Начнем с тебя")).to_be_visible()
            page.wait_for_timeout(650)
            expect(page.locator(".reg__button")).to_be_visible()
            page.get_by_placeholder("Имя", exact=True).fill("садовод")
            page.get_by_placeholder("Пароль", exact=True).fill("123")
            page.get_by_placeholder("Подтвердите пароль").fill("123")
            page.locator(".reg__button").click()
            expect(page.get_by_text("Пароль должен содержать минимум 8 символов")).to_be_visible()
            page.wait_for_timeout(700)
            if width == 390 and os.environ.get("SMOKE_SCREENSHOTS"): page.screenshot(path="../../smoke-registration.png")
            page.get_by_role("button", name="Уже есть аккаунт? Войти").click()
            expect(page.get_by_role("heading", name="Снова вместе!")).to_be_visible()
            expect(page.locator(".reg--login .reg__button")).to_be_visible()
            page.locator(".reg--login").get_by_placeholder("Имя", exact=True).fill("садовод")
            page.locator(".reg--login").get_by_placeholder("Пароль", exact=True).fill("password123")
            page.locator(".reg--login").get_by_role("button", name="Войти", exact=True).click()
            expect(page.get_by_role("button", name="Открыть растение Базилик")).to_be_visible()
            context.close()
            print(f"PASS registration validation and login {width}×{height}")
        browser.close()
finally:
    server.terminate()
    server.wait(timeout=10)
