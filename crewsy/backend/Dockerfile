FROM python:3.11-slim

WORKDIR /app

# System deps needed to build psycopg2 etc.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

# entrypoint.sh: "flask db upgrade" + "flask run". Run through sh so it works
# even if the file loses its exec bit / gets CRLF line endings on Windows.
CMD ["sh", "-c", "sed 's/\r$//' entrypoint.sh | sh"]
