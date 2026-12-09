# Blu-ray Archiver: build and install the window app, run the tests.
#   make install   build app/Sources into ~/Applications/Blu-ray/Blu-ray Archiver.app (the default)
#   make open      install, then open the app
#   make test      the Pictures regression tests (sparse mirror, fake drive; nothing real is moved)
# install refuses while a disc is burning, and quits the app first if it is open.
APP := $(HOME)/Applications/Blu-ray/Blu-ray Archiver.app

.PHONY: install open test

install:
	@if pgrep -qf 'drutil.*burn'; then echo 'A disc is burning: install after it finishes.'; exit 1; fi
	@if pgrep -qf 'Blu-ray Archiver.app/Contents/MacOS'; then \
		echo 'Quitting Blu-ray Archiver to replace it'; osascript -e 'quit app "Blu-ray Archiver"'; sleep 1; fi
	@app/build.sh

open: install
	open "$(APP)"

test:
	python3 -I tests/test_pictures.py
