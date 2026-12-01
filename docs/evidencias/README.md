# Evidencias del Proyecto Final

Los archivos de esta tabla corresponden a `rg-santivanez-pf` y a datos sintéticos. Las capturas y resultados APF2 conservados con otros nombres corresponden a su fecha original.

| ID | Archivo | Prueba |
| --- | --- | --- |
| E-01 | [Versión y huellas](E-01-version-codigo.json) | Base Git y archivos aplicados a cada VM |
| E-02 | [Restauración APF2](E-02-restauracion-apf2.json) | Dos bases y ocho tablas contrastadas con su copia |
| E-03 | [Flujo y persistencia](E-03-flujo-y-persistencia.json) | Suite del portal de personal, persistencia y estado de sus comprobaciones |
| E-04 | [Monitoreo, carga y fallas](E-04-monitoreo-y-carga.json) | Métricas, escalamiento, alertas y recuperación |
| E-05 | [Inventario Azure](E-05-infraestructura-azure.json) | Grupo, VNet, NSG, rutas, NAT, discos y acceso |
| E-06 | Registro local de versión y contribuciones | Rama de trabajo, revisión técnica y referencias de autoría |
| E-07 | [Tablero](E-07-tablero-azure.png) | Visualización de la sesión de prueba E-04 |
| E-08 | [Portal público](E-08-portal-azure.png) | Captura del entorno final con datos sintéticos |
| E-09 | [Flujo público](E-09-flujo-publico.json) | Solicitud, consulta y cancelación vía el portal externo |

Los JSON registran el instante de ejecución en UTC. El RPO de 24 horas es un objetivo con copias diarias propuestas. La medición de restauración parte de una copia conocida y de infraestructura ya iniciada. La escala de API ocurre dentro de una misma VM.
