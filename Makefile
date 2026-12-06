.PHONY: images exchange-up exchange-down trade-smoke main-check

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
