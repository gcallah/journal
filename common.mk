# common make vars and targets:
export PANDOC = pandoc
export HEROKU_APP = kou-kou-api
export PYLINT = flake8
export PYLINTFLAGS = --exclude=__main__.py

# Storage: a SQLite file by default. For MongoDB, run with
# DATABASE=MongoDB (LOCAL_MONGO=1 points it at a local server).
# Tests use their own test_ database either way.
JOURNAL_ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
export DATABASE ?= sqlite
export SQLITE_LOC ?= $(JOURNAL_ROOT)/data
export LOCAL_MONGO ?= 1

PYTHONFILES = $(shell ls *.py)
PYTESTFLAGS = -vv --verbose --cov-branch --cov-report term-missing --tb=short -W ignore::FutureWarning

MAIL_METHOD = api

FORCE:

tests: lint pytests

lint: $(patsubst %.py,%.pylint,$(PYTHONFILES))

%.pylint:
	$(PYLINT) $(PYLINTFLAGS) $*.py

pytests: FORCE
	echo $(USER_DB_FILE)
	export TEST_DB=1; pytest $(PYTESTFLAGS) --cov=$(PKG)

# test a python file:
%.py: FORCE
	$(PYLINT) $(PYLINTFLAGS) $@
	export TEST_DB=1; pytest $(PYTESTFLAGS) tests/test_$*.py

nocrud:
	-rm *~
	-rm *.log
	-rm *.out
	-rm .*swp
	-rm $(TESTDIR)/*~
