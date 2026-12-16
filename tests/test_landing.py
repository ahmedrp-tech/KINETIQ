"""Static landing integration/asset tests. Actual Spline loading is a live browser check."""
from pathlib import Path
import hashlib
import json
import unittest

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'apps/web/src'
POSTER=ROOT/'apps/web/public/landing/nexbot-poster.webp'

class TestLanding(unittest.TestCase):
    def test_poster_asset(self):
        content=POSTER.read_bytes()
        self.assertEqual(content[:4], b'RIFF')
        self.assertEqual(content[8:12], b'WEBP')
        self.assertGreater(len(content), 5000)
        self.assertEqual(hashlib.sha256(content).hexdigest(), 'bd337158ec25e7f4d07ad6db059448607b0e026ac8b678fe4c4c714af2add28b')

    def test_exact_scene_pinned_runtime(self):
        mount=(SRC/'features/landing/nexbot.ts').read_text()
        self.assertIn('https://prod.spline.design/kZDDjO5HuC9GJUM2/scene.splinecode', mount)
        self.assertIn("await app.load(NEXBOT_SCENE", mount)
        self.assertIn("app.setGlobalEvents(true)", mount)
        self.assertIn("instance.dispose()", mount)
        self.assertIn("controller.abort()", mount)
        lock=json.loads((ROOT/'package-lock.json').read_text())
        package=json.loads((ROOT/'apps/web/package.json').read_text())
        self.assertEqual(package['dependencies']['@splinetool/runtime'], '1.12.52')
        self.assertEqual(lock['packages']['node_modules/@splinetool/runtime']['version'], '1.12.52')

    def test_fallback_and_home_link(self):
        page=(SRC/'app/page.tsx').read_text()
        css=(SRC/'app/entry.css').read_text()
        workspace=(SRC/'features/control/workspace.tsx').read_text()
        self.assertIn('mountNexbot(portrait.current,canvas.current)',page)
        self.assertIn('data-scene="still"',page)
        self.assertIn('/landing/nexbot-poster.webp',css)
        self.assertIn('data-scene="ready"',css)
        self.assertIn('onExit={goHome}',page)
        self.assertIn('onClick={onExit} aria-label="KINETIQ home"', workspace)
        self.assertIn('NEXBOT by aximoris',page)
        self.assertIn('creativecommons.org/licenses/by/4.0/',page)
        self.assertNotIn('Pause scene',page)
        self.assertNotIn('Exit lab',workspace)

    def test_credits_dialog(self):
        page=(SRC/'app/page.tsx').read_text()
        css=(SRC/'app/entry.css').read_text()
        trigger=page.split('<footer className="scene-credit">',1)[1].split('<dialog',1)[0]
        self.assertIn('>Credits</button>',trigger)
        self.assertIn('aria-haspopup="dialog"',trigger)
        self.assertIn('credits.current?.showModal()',trigger)
        self.assertNotIn('<a ',trigger)
        modal=page.split('<dialog',1)[1].split('</dialog>',1)[0]
        self.assertIn('NEXBOT by aximoris',modal)
        self.assertIn('href={NEXBOT_SOURCE}',modal)
        self.assertIn('https://creativecommons.org/licenses/by/4.0/',modal)
        self.assertIn('credits.current?.close()',modal)
        self.assertIn('aria-labelledby="credits-title"',modal)
        self.assertIn('.credits-dialog::backdrop',css)


if __name__=='__main__':
    unittest.main()
