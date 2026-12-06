.PHONY: images exchange-up exchange-down

images:
	./scripts/build_images.sh exchange

exchange-up:
	docker compose -f services/exchange/compose.yaml up --detach --wait

exchange-down:
	docker compose -f services/exchange/compose.yaml down --volumes
