FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY iot_gateway ./iot_gateway
EXPOSE 8000
ENTRYPOINT ["python", "-m", "iot_gateway"]
CMD ["--simulate", "--mqtt-host", "mosquitto", "--db", "/data/readings.db"]
