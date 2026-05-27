# Artefatos Hermes

Este pacote foi preparado para ser publicado como um repositorio `oci-hermes`.

## Fonte

- `README.md`: guia principal do deploy Hermes em OCI.
- `SPECIFICATIONS.md`: perfil tecnico sem segredos.
- `agents/hermes-gptoss-grok-web/`: identidade, diretrizes e patch de configuracao do agente Hermes.
- `agents/hermes-gptoss-grok-web/plugins/oci-responses-grok-web/`: plugin OpenClaw para OCI Responses/Grok.
- `infra/`: caminhos de infraestrutura manual e Terraform Resource Manager.
- `docs/hermes_oci_inventory_template.md`: template de auditoria pos-deploy sem segredos.
- `ui/`: UI demo Hermes em Python, instalador OL9, Terraform opcional e testes.

## Builds Gerados

- `infra/terraform/oci-trial-deploy/dist/oci-hermes-resource-manager.zip`
- `ui/dist/hermes-demo-ui.tar.gz`

Recrie os builds com:

```bash
cd infra/terraform/oci-trial-deploy
./build-resource-manager-zip.sh

cd ../../../ui
./scripts/package_for_oci.sh
```

## Segredos

Nao coloque no Git arquivos como `gateway.systemd.env`, `terraform.tfvars`, `.env`, estados Terraform, tokens OAuth, caches de canal ou backups de conversas.
