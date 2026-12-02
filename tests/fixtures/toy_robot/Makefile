# Toy robot repo Makefile: the thin file a robot repo writes (set variables, include robot_body's mk/robot.mk).
ROBOT = toy
PROFILE_FILE = profile/toy.yaml
SIM_MODES = mujoco issac symbolic
SIM_DEFAULT = mujoco
ROS_DISTRO ?= humble
SIM_CONTAINER = toy_sim_$(ROS_DISTRO)
# what serves each sim inside the container (symbolic has its own targets below, so it needs none)
SIM_CMD_mujoco = toy-serve --mode mujoco
SIM_CMD_issac = toy-serve --mode issac
SIM_OWN_MODES = symbolic
# REAL_RUN / REAL_TERMINATE / REAL_STATUS / REAL_LOGS are left unset here: a test gives them on the command line
ROBOT_BODY_DIR ?= $(abspath $(CURDIR)/../../..)
include $(ROBOT_BODY_DIR)/mk/robot.mk

# an own mode: the robot repo writes the four targets itself (here: host process, no container)
run-symbolic terminate-symbolic status-symbolic logs-symbolic:
	@echo "toy symbolic $(@:%-symbolic=%)"
