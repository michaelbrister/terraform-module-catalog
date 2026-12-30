.PHONY: check site local
check:
	python3 -m unittest -v
	node test_ui.cjs
site:
	python3 catalog.py
local:
	python3 catalog.py --workspace ..
