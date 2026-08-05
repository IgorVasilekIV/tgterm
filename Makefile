.PHONY: run install up stop down logs

run:
	python3 main.py

install:
	pip install -r requirements.txt

up:
	docker-compose up -d

stop:
	docker-compose stop

down:
	docker-compose down

logs:
	docker-compose logs -f