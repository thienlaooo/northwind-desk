.PHONY: images exchange-up exchange-down trade-smoke main-check oracle dev

images:
	./scripts/build_images.sh exchange mail chat main

exchange-up:
	docker compose -f services/exchange/compose.yaml up --detach --wait

exchange-down:
	docker compose -f services/exchange/compose.yaml down --volumes

trade-smoke:
	./scripts/smoke_trade_cli.sh

main-check:
	./scripts/check_main_image.sh

N ?= 20

oracle:
	./scripts/run_oracle_checks.sh --count $(N)

dev:
	docker compose -f runlog/compose.yaml up --build --detach --wait
