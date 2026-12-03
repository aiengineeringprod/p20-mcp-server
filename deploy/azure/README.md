# Azure deployment boundary (not validated)

`main.bicep` sketches the Container Apps boundary: a managed environment with Log Analytics, an
internal API app and an external UI app. It has not been built with `az bicep build` or deployed.
Before use, add PostgreSQL Flexible Server with managed identity, Key Vault secrets, and a private
network path from the UI to the API. No live Azure resources were created for this project.
