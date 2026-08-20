setup:
	python -m pip install -r requirements.txt
build:
	python db/build_db.py
	python src/analytics/populate_ratios.py
	python src/analytics/alerts.py
dashboard:
	streamlit run src/dashboard/app.py
api:
	uvicorn src.api.main:app --port 8000
test:
	pytest -q
