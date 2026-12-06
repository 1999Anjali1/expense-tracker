# 1. Start from an official, small Python image
FROM python:3.13-slim

# 2. Work inside the /app folder in the container
WORKDIR /app

# 3. Install the packages first (Docker caches this step if requirements.txt has not changed)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4. Copy the project code
COPY . .

# 5. Keep the database in /data, so it can be stored outside the container (a volume)
ENV DATA_FILE=/data/expenses.db
RUN mkdir -p /data

# 6. The app listens on port 8000
EXPOSE 8000

# 7. Start the web server (0.0.0.0 = accept connections from outside the container)
CMD ["uvicorn", "web:app", "--host", "0.0.0.0", "--port", "8000"]
