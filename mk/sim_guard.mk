# Guarded container calls for the terminate/status/logs targets of a robot repo (include this file; no container logic of its own).
# The robot repo sets: SIM_CONTAINER (its container), SCENE_CALL (the command that runs ONE action in the container; the action
# word is appended) and optionally DOCKER (default docker; tests set DOCKER=echo so `make -n` and real runs touch no container).
DOCKER ?= docker
# shell test: exit 0 when the container is running (the inspect error is hidden on purpose: a missing container is "not running")
IS_RUNNING = [ "$$($(DOCKER) container inspect -f '{{.State.Status}}' $(SIM_CONTAINER) 2>/dev/null)" = running ]
# $(call SIM_GUARDED,<action>,<message when the container is not running>): one shell line, so it works with or without .ONESHELL
SIM_GUARDED = if $(IS_RUNNING); then $(SCENE_CALL) $(1); else echo "$(2)"; fi
