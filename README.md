# Clínica Santivañez · Proyecto Final

Servicios Cloud, sección 42880, ciclo 2026-2. El laboratorio de Azure North Central US ejecuta los portales de citas y de personal con datos sintéticos. El grupo se identifica como `rg-santivanez-pf`.

## Demostración

El [portal público](http://santivanez-pf-bjc6ivepiobcy.northcentralus.cloudapp.azure.com/) permite solicitar, consultar y cancelar una cita. La confirmación corresponde a recepción. El portal de personal escucha solo en loopback de `vm-private-pf`; ejecutar las verificaciones mediante Azure Run Command. La infraestructura usa HTTP para datos de laboratorio. [Arquitectura del proyecto final](docs/arquitectura-pf.png).

## Requisitos e inicio local

Docker Desktop con contenedores Linux, Docker Compose moderno y Node 22 o posterior. Desde la raíz:

```powershell
node scripts/setup.mjs
docker compose build
docker compose up -d --wait
```

Citas en `http://localhost:8080`. Personal en `http://localhost:8081`. Accesos sintéticos en `config/accesos-locales.txt`, excluido de Git. La inicialización omite un `.env` existente. Los valores nuevos se aplican al crear las bases. Conservar los volúmenes usando `docker compose down` sin `--volumes`.

## Despliegue reproducible en Azure

1. Confirmar Azure for Students, cuota de VM x64 y saldo. Requiere Azure CLI, Bicep y una llave pública SSH para la VM. El NSG mantiene cerrado el puerto de administración.
2. Usar `infra/final/main.bicep` para validar y aprovisionar en `rg-santivanez-pf`. Los parámetros privados se mantienen fuera de Git. El bootstrap usa el SHA público del APF2 para construir la base.
3. Aplicar en cada VM los archivos de la revisión final registrados en `docs/evidencias/E-01-version-codigo.json` mediante Run Command. En la VM privada ejecutar `bash infra/final/activate.sh`. En la web ejecutar `docker compose --env-file .env -f infra/azure/compose.public.yaml up -d --build --wait`.
4. Si se utiliza el respaldo particular de APF2, restaurarlo antes de activar el override final. Usar `restore-apf2.sh` solamente para el respaldo con las huellas preestablecidas, bajo Azure Run Command y parámetros protegidos. Se reemplazan tablas en el laboratorio. En una instalación limpia se inicializan datos sintéticos normalmente.

```powershell
node scripts/setup-azure.mjs --commit=ca0bc416e21185036e4dac3c82fc4f229b04ae9f --public-vm-size=Standard_B2ats_v2 --private-vm-size=Standard_B2als_v2
az group create -n rg-santivanez-pf -l northcentralus
az deployment group validate -g rg-santivanez-pf --template-file infra/final/main.bicep --parameters '@config/azure-local.parameters.json'
az deployment group create -g rg-santivanez-pf -n santivanez-pf-base --template-file infra/final/main.bicep --parameters '@config/azure-local.parameters.json'
```

El procedimiento de activación incorpora un gateway Nginx en la VM privada que descubre réplicas con Docker DNS. El Nginx externo mantiene el mismo destino 3000 y oculta la cabecera de la réplica. El Compose final conserva la base PostgreSQL y la VNet de Azure sin exponer puertos adicionales. La entrada del personal continúa en loopback.

## Verificación y observabilidad

Las pruebas controladas se ejecutan solo sobre el laboratorio. En la VM privada, desde `/opt/santivanez` como operador autorizado:

```bash
bash infra/final/verify.sh
python3 tests/exercise-final.py tmp/pf-operaciones.json
```

La primera suite recorre el flujo, verifica acciones por rol, recrea ambas bases y comprueba restauración temporal. La segunda compara 1 y 2 réplicas en el mismo host con 240 peticiones por ronda y 12 hilos. Luego detiene una réplica y una API de personal de forma controlada. La prueba levanta nuevamente el servicio detenido. Usa HTTP interno y consulta `SELECT 1` por petición. Mide disponibilidad, p95 y errores en una ventana de 20 sondeos y registra cambios de alerta. El dashboard publicado representa la sesión medida.

## Operación y diagnóstico

- Si la página deja de responder después del apagado programado, verificar que ambas VMs estén en ejecución. El apagado programado es a las 03:00, hora de Lima.
- Si `/health` responde 502, desde Azure Run Command comprobar el estado de Docker, gateway, API pública y PostgreSQL. Revisar `docker compose ps` y `logs` con la configuración final. No abrir SSH, PostgreSQL ni el portal privado como solución.
- Si falla la agenda, revisar salud de la API interna, agente y colas. Las bases persisten en `/srv/santivanez`. Al recrear contenedores preservar su montaje.
- Para retroceder una actualización, restaurar los archivos de la revisión anterior desde el repositorio, volver a construir y validar la salud y el flujo. Antes de cualquier migración incompatible, generar y verificar un respaldo.
- Para detener el cómputo, desasignar ambas VMs. NAT, IP y discos consumen créditos mientras existan. Conservar respaldos y evidencias antes de retirar el grupo.

```powershell
az vm start -g rg-santivanez-pf -n vm-private-pf
az vm start -g rg-santivanez-pf -n vm-web-pf
az vm deallocate -g rg-santivanez-pf -n vm-web-pf
az vm deallocate -g rg-santivanez-pf -n vm-private-pf
```

## Estructura

| Ruta | Contenido |
|---|---|
| `app/` | Portales, API, acceso a datos y agente |
| `docker/` | Dockerfiles y Nginx público |
| `infra/final/` | Bicep, overlay, gateway, activación y verificación |
| `monitoring/` | Sondas y reglas de detección |
| `tests/` | Integración funcional, protocolo y carga/fallas |
| `config/ejemplos.env` | Variables de ejemplo |
| `docs/` | Diagramas y evidencias actuales |

El informe para evaluación incluye la trazabilidad y las limitaciones. El entorno académico cubre fallas de procesos con una VM privada compartida. TLS, copia diaria automatizada y redundancia entre hosts quedan para producción.
