FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY . /app
ENV FLASK_APP=run.py
ENV FLASK_ENV=production
EXPOSE 5000
CMD ["python", "run.py", "run"]
