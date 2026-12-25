.PHONY: clean marts questions economics experiment launch queries report test all app

clean:
	python -m src.clean

marts: clean
	python -m src.build_marts

questions: marts
	python -m src.build_marts

economics: marts
	python -m analysis.economics

experiment: marts
	python -m analysis.experiment

launch: marts
	python -m analysis.launch_did

queries: marts
	python -m sql.run_answers

report: all queries
	python -m analysis.render_report

test: experiment
	python -m unittest tests.test_metrics

all: economics experiment launch test queries

app: all
	streamlit run app/streamlit_app.py
