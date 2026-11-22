FROM python:3.12-alpine
RUN adduser -D -H challenge
WORKDIR /app
COPY app.py .
USER challenge
EXPOSE 8080
CMD ["python", "-u", "app.py"]
