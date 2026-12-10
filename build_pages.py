"""Export the Tripwire demo to a static directory for GitHub Pages."""

import argparse
from shutil import copyfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
SOURCE = (
    "receipt_workflow.py", "receipt_walkthrough.py", "cord_one_fault.py",
    "cord_rounding.py", "cord_product_review.py", "cord_review.py",
    "tripwire/__init__.py", "tripwire/runtime.py", "tripwire/faults.py",
)


def build(destination, video=None):
    destination.mkdir(parents=True, exist_ok=True)
    (destination / '.nojekyll').touch()
    for name in ('style.css', 'app.js', 'browser.js', 'worker.js'):
        (destination / name).write_bytes((ROOT / 'demo' / name).read_bytes())
    html = (ROOT / 'demo/index.html').read_text()
    html = html.replace('  <script defer src="./app.js">', (
        '  <script defer src="./browser.js"></script>\n  <script defer src="./app.js">'
    ))
    if video is not None:
        copyfile(video, destination / 'tripwire-walkthrough.mp4')
        html = html.replace('    </header>', (
            '      <p><a href="./tripwire-walkthrough.mp4">Watch the technical walkthrough</a></p>\n'
            '    </header>'
        ))
    (destination / 'index.html').write_text(html)
    with ZipFile(destination / 'workflow.zip', 'w', compression=ZIP_DEFLATED) as bundle:
        for name in SOURCE:
            bundle.write(ROOT / name, name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--video', type=Path, help='technical walkthrough MP4 to publish')
    options = parser.parse_args()
    build(options.destination, options.video)
