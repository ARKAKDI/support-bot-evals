.PHONY: test offline evals

test:
	python -m pytest -q

offline:
	python -m supportevals run --models offline/no-retrieval,offline/extractive,offline/extractive-guarded --out reports/latest

evals:
	python -m supportevals run --models models.txt --out reports/latest
