// Deployment boundary for the P20 MCP server. Not validated in this run: no Azure CLI or Bicep build
// was executed. Treat it as a starting point to review, not as tested infrastructure.
@description('Azure region for all resources.')
param location string = resourceGroup().location

@description('Container image for the API (built from backend/Dockerfile, runtime target).')
param apiImage string

@description('Container image for the UI (built from frontend/Dockerfile).')
param uiImage string

@description('Name prefix for resources.')
param prefix string = 'p20mcp'

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${prefix}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${prefix}-api'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      ingress: { external: false, targetPort: 8000 }
    }
    template: {
      containers: [
        {
          name: 'api'
          image: apiImage
          // Secrets (database password, API keys) belong in Key Vault or Container Apps secrets.
          // Managed identity should replace database passwords in the production variant.
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 3 }
    }
  }
}

resource ui 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${prefix}-ui'
  location: location
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      ingress: { external: true, targetPort: 8080 }
    }
    template: {
      containers: [
        {
          name: 'ui'
          image: uiImage
          env: [{ name: 'BACKEND_UPSTREAM', value: 'https://${api.properties.configuration.ingress.fqdn}' }]
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 2 }
    }
  }
}

output uiUrl string = 'https://${ui.properties.configuration.ingress.fqdn}'
