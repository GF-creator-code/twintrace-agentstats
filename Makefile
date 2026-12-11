# Synthetic pilot. Writes gitignored reports/pilot_synth_*.json.
# Those numbers are the in-repo smoke detector on fixtures/synthetic.

PYTHON ?= $(shell command -v python >/dev/null 2>&1 && echo python || echo python3)

.PHONY: pilot-synth test

pilot-synth:
	PYTHONPATH=agentstats/src $(PYTHON) -m twintrace.pilot.synth --fixtures fixtures/synthetic --out-dir reports --n-boot 2000 --seed 0

test:
	$(PYTHON) -m pytest -q
