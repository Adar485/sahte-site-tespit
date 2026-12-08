"""Artifact extraction compatibility without network or a browser process."""
import asyncio
from io import BytesIO
from types import SimpleNamespace

from PIL import Image
from app.services.capture.browser import _artifacts, _PAGE_SCRIPT, CaptureConfig, CaptureOutcome, VIEWPORT
from scripts.archive_inputs import static_text


def test_stored_text_matches_training_extractor_not_browser_innertext(tmp_path):
    markup = '<html lang="tr"><head><title>Başlık</title></head><body><p>Merhaba dünya. Bu metin yalnızca biçim uyumluluğunu doğrulamak için yazılmıştır.</p><p class="hidden">CSS sınıfı statik ayrıştırıcıda görünür.</p><script>DO_NOT_INCLUDE_SCRIPT</script><p hidden>DO_NOT_INCLUDE_HIDDEN</p></body></html>'
    class Page:
        url = "https://example.com/"
        async def evaluate(self, script, *args):
            if script == _PAGE_SCRIPT:
                return {"text": "DIFFERENT_BROWSER_TEXT", "length": 22, "htmlLength": len(markup),
                        "title": "Başlık", "blank": False, "captchaWidget": False, "scrollY": 0}
            return 123
        async def content(self): return markup
        async def screenshot(self, **kwargs):
            data = BytesIO();Image.new("RGB", (VIEWPORT["width"], VIEWPORT["height"]), "white").save(data, format="PNG")
            return data.getvalue()
    outcome = CaptureOutcome(details={"signals": {"blank": False, "captcha": False}})
    visit = SimpleNamespace(outcome=outcome, config=CaptureConfig(), navigations=[], directory=tmp_path)
    asyncio.run(_artifacts(Page(), visit))
    saved = (tmp_path / "visible_text.txt").read_text(encoding="utf-8")
    assert saved == static_text((tmp_path / "page.html").read_text(encoding="utf-8"), 500_000)[0]
    assert "DIFFERENT_BROWSER_TEXT" not in saved and "DO_NOT_INCLUDE" not in saved
    assert outcome.details["textPolicy"] == "archive-static-text-500000-v1"
    assert outcome.details["contentReviewFlags"] == []
    assert outcome.text_length == len(saved) and outcome.details["consistent"] is True
    with Image.open(tmp_path / "screenshot.png") as image: assert image.size == (1280, 960)
