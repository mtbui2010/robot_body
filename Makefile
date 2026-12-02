# make install | make run (includes make terminate) | make terminate | make test | make ci
-include env.local.mk
PY ?= $(if $(wildcard $(HOME)/miniforge3/envs/sym/bin/python),$(HOME)/miniforge3/envs/sym/bin/python,python3)
RUN_CMD ?=
RUN_ROOT ?= run
PID_FILE := $(RUN_ROOT)/.app.pid
# kernel start time of a pid (field 22 of /proc/PID/stat): tells our process from a later one that reused the pid
START_STAMP := sh -c 'sed "s/.*) //" /proc/$$1/stat | cut -d" " -f20' --
.PHONY: install run terminate test ci help
SHELL := /bin/bash
.ONESHELL:

help:
	@sed -n '1p' Makefile

install:
	$(PY) -m venv .venv
	.venv/bin/python -m pip install -q --upgrade pip
	@if [ -f pyproject.toml ]; then .venv/bin/python -m pip install -q -e .; else echo "nothing to install yet: add dependencies here"; fi

# run includes terminate: a second `make run` restarts what this Makefile started (set RUN_CMD, e.g. RUN_CMD='.venv/bin/python -m NAME')
run: terminate
	@[ -n "$(RUN_CMD)" ] || { echo "nothing to run yet: set RUN_CMD (env.local.mk or make run RUN_CMD=...)"; exit 0; }
	mkdir -p $(RUN_ROOT)
	setsid nohup $(RUN_CMD) > $(RUN_ROOT)/app.log 2>&1 &
	pid=$$!; echo "$$pid $$($(START_STAMP) $$pid)" > $(PID_FILE)
	echo "started pid $$pid (log: $(RUN_ROOT)/app.log)"

terminate:
	@if [ ! -f "$(PID_FILE)" ]; then echo "nothing started by this Makefile"; exit 0; fi
	read pid stamp < "$(PID_FILE)"
	if ! kill -0 $$pid 2>/dev/null; then echo "pid $$pid already gone"
	elif [ "$$($(START_STAMP) $$pid)" != "$$stamp" ]; then echo "pid $$pid is not the process this Makefile started (pid reused): left alone"
	else kill $$pid; echo "stopped pid $$pid"; fi
	rm -f "$(PID_FILE)"

# pytest runs every test (the old unittest discover skipped all pytest-style ones silently)
test:
	@$(PY) -c "import pytest" || { echo "pytest is missing for $(PY): set PY=<python with pytest>"; exit 1; }
	$(PY) -B -m pytest -q -p no:cacheprovider tests

# ci = what must be green before a change is done
ci: test
