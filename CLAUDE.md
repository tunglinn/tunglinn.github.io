# tunglinn.github.io
Plain Jekyll on GitHub Pages. No theme, no build step, no npm.

## Rules
- Simple and direct. Less is more, in code and in words.
- Add content by adding a file with front matter. Don't add code for it.
- No new dependencies, frameworks, or JS unless there is no other way.
- One stylesheet. No classes you don't use.
- Write short. One sentence beats three. Cut adjectives.
- Before adding a feature, ask: can this be front matter, or deleted instead?

## Where things live
- Landing: _data/now.yml
- Reading: _data/reading.yml (newest first; add finished: date when done)
- Projects: _projects/YYYY-MM-DD-<name>.md (description, demo, repo, updates)
- Portfolio: _portfolio/YYYY-MM-DD-<name>.md (role, org, dates, description)
- Thoughts: _data/thoughts.yml (newest first; replies oldest first)
- To add a thought, reflection, or status update: python3 _scripts/site.py (a menu)
- Notebook: _posts/YYYY-MM-DD-title.md
- Nav: _config.yml
- Images: img/<name>.<ext>, where <name> matches the item's file without the date. Picked up automatically.
- Location map: img/maps/<location slug>.svg (streets) and <location slug>-metro.svg (animated metro), for the landing banner and empty project cards. When location changes in now.yml, update timezone too, then run: python3 _scripts/map.py "City, Country" <lat> <lon> 3  (Taipei: 25.045 121.544 3). Map settings are at the top of each section in the script.

New front-matter field? Add it to the diagram in sitemap.html.
