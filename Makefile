install:
	python -m pip install -e ".[dev,dashboard]"
test:
	pytest -q
serve:
	arbitrator serve
dashboard:
	streamlit run dashboard/app.py
demo:
	arbitrator demo
