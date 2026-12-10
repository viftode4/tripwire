FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY receipt_demo.py receipt_workflow.py receipt_walkthrough.py cord_rounding.py cord_one_fault.py cord_product_review.py cord_review.py ./
COPY tripwire/*.py ./tripwire/
COPY demo/ ./demo/
USER 65534:65534
EXPOSE 8765
CMD ["python", "receipt_demo.py", "--host", "0.0.0.0"]
