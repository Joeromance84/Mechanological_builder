version: '3.9'
services:
  router:
    build: ./router
    ports:
      - "8000:8000"
    environment:
      - REDIS_URL=redis://redis:6379
    depends_on:
      - redis

  governance_v1:
    build: ./governance_v1
    environment:
      - REDIS_URL=redis://redis:6379
      - VERSION=1.0
    volumes:
      - metadata:/app/metadata
    depends_on:
      - redis

  governance_v2:
    build: ./governance_v2
    environment:
      - REDIS_URL=redis://redis:6379
      - VERSION=2.0
    volumes:
      - metadata:/app/metadata
    depends_on:
      - redis

  dataset_mirror_v1:
    build: ./dataset_mirror_v1
    environment:
      - REDIS_URL=redis://redis:6379
      - VERSION=1.0
    volumes:
      - metadata:/app/metadata
    depends_on:
      - redis

  redis:
    image: redis:7.0
    ports:
      - "6379:6379"

volumes:
  metadata:
