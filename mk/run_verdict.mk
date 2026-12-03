# `make run` ends with one line: RUNNING / FINISHED / FAILED (robot_body/ports/verdict.py; docs/makefile.md "The run verdict").
# A robot repo's Makefile sets RUN_ROBOT, includes this file near the top and puts the rest inside `ifndef RUN_VERDICT_WRAP`:
# the goal `run` then only starts `make run` again under the verdict tool, so a failure anywhere (even while make reads the
# Makefile) gets a verdict. The inner make describes what to check: `define RUN_SPEC` ... then $(RUN_VERDICT_WRITE) at its end.
# Optional: RUN_VERDICT=0 (no wrapper), RUN_VERDICT_GOALS, RUN_VERDICT_LOG_DIR, RUN_VERDICT_MODE, RUN_VERDICT_PY.
RUN_VERDICT ?= 1
RUN_VERDICT_GOALS ?= run sim
RUN_VERDICT_PY ?= python3
RUN_VERDICT_LOG_DIR ?= $(CURDIR)/run
RUN_VERDICT_BODY := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))..)
RUN_VERDICT_MAKEFILE := $(abspath $(firstword $(MAKEFILE_LIST)))
# a dry run stays what it was: `n` is among the one-letter flags, which come first in MAKEFLAGS
RUN_VERDICT_DRY := $(findstring n,$(firstword -$(MAKEFLAGS)))

# wrap only one run goal on its own, from outside the tool (ROBOT_RUN_SPEC marks the inner make)
RUN_VERDICT_WRAP :=
ifeq ($(words $(MAKECMDGOALS)) $(filter $(RUN_VERDICT_GOALS),$(MAKECMDGOALS)),1 $(MAKECMDGOALS))
  ifeq ($(ROBOT_RUN_SPEC)$(RUN_VERDICT_DRY)$(filter 0,$(RUN_VERDICT)),)
    # a machine without this python (a fresh install) runs as before, without the verdict line
    RUN_VERDICT_WRAP := $(if $(shell command -v $(RUN_VERDICT_PY) 2>/dev/null),1)
  endif
endif

# inside the tool: write RUN_SPEC (sub-makes with other goals, such as an install step, must not overwrite it)
RUN_VERDICT_WRITE = $(if $(and $(ROBOT_RUN_SPEC),$(filter $(RUN_VERDICT_GOALS),$(MAKECMDGOALS))),$(file >$(ROBOT_RUN_SPEC),$(RUN_SPEC)))

ifdef RUN_VERDICT_WRAP
# the mode of the line when make stops before it can describe itself
RUN_VERDICT_MODE ?= $(or $(strip $(SIM)),$(if $(filter run,$(MAKECMDGOALS)),real,sim))
.PHONY: $(MAKECMDGOALS)
$(MAKECMDGOALS):
	@exec env PYTHONPATH="$(RUN_VERDICT_BODY)$${PYTHONPATH:+:$$PYTHONPATH}" $(RUN_VERDICT_PY) -m robot_body.ports.verdict \
	  --robot $(RUN_ROBOT) --mode $(RUN_VERDICT_MODE) --log "$(RUN_VERDICT_LOG_DIR)/last-$@-$(RUN_VERDICT_MODE).log" \
	  -- $(MAKE) --no-print-directory -f "$(RUN_VERDICT_MAKEFILE)" $@
endif
