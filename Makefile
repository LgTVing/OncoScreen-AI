# Lệnh tắt cho dev. Trên Windows dùng Git Bash hoặc chạy lệnh tương ứng trong scripts/
.PHONY: setup ai backend frontend ingest test lint report

setup:            ## Cài đặt cả 3 khối
	pip install -r requirements.txt
	cd frontend && npm install

ingest:           ## Nạp guideline vào vector DB
	cd ai_core && python scripts/ingest.py

backend:          ## Chạy FastAPI
	cd backend && uvicorn app.main:app --reload --port 8000

frontend:         ## Chạy Next.js
	cd frontend && npm run dev

test:             ## Test toàn bộ
	cd ai_core && pytest -q
	cd backend && pytest -q
	cd frontend && npm test --if-present

lint:
	cd ai_core && ruff check .
	cd backend && ruff check .
	cd frontend && npm run lint

report:           ## Dựng báo cáo LaTeX → docs/report/latex/build/main.pdf
	cd docs/report/latex && latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error -outdir=build main.tex
