workers = 1
worker_class = "gthread"
threads = 8
timeout = 60
max_requests = 1000
max_requests_jitter = 100
bind = "0.0.0.0:8080"  # Cloud Run expects port 8080
