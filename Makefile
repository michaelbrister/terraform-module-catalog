.PHONY: check site local
check:
	python3 -m unittest -v
site:
	python3 catalog.py
local:
	python3 catalog.py --workspace ..
