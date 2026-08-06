.PHONY: run install up stop down logs

run:
	python3 main.py

install:
	pip install -r requirements.txt