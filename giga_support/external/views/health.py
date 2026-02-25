import traceback
from django.db import connection
from rest_framework.decorators import api_view
from rest_framework.response import Response

from logger import Backend
from clients.elastic import elastic_client


@api_view(["GET"])
def get_instance_health_check(request):
    """
    Health check endpoint that verifies application health by testing connectivity
    to critical dependencies (database, Elasticsearchf).
    """

    health_status = {
        "status": "Healthy",
        "components": {
            "database": {"status": "Unknown"},
            "elasticsearch": {"status": "Unknown"},
        },
    }
    system_healthy = True

    try:
        # Test database connectivity
        try:
            connection.ensure_connection()
            health_status["components"]["database"] = {"status": "Connected"}
            Backend.info("Database connectivity verification successful")
        except Exception as db_error:
            health_status["components"]["database"] = {
                "status": "Disconnected",
                "message": str(db_error),
            }
            system_healthy = False
            Backend.error(
                f"Database connectivity failure: {str(db_error)}, traceback: {traceback.format_exc()}"
            )

        # Test Elasticsearch connectivity
        try:
            es_health = elastic_client.client.cluster.health()
            cluster_status = es_health.get("status")

            if es_health and cluster_status in ["green", "yellow"]:
                health_status["components"]["elasticsearch"] = {
                    "status": "Connected",
                    "cluster_status": cluster_status,
                }
                Backend.info(
                    f"Elasticsearch connectivity verification successful (cluster: {cluster_status})"
                )
            else:
                health_status["components"]["elasticsearch"] = {
                    "status": "Degraded",
                    "cluster_status": cluster_status,
                }
                system_healthy = False
                Backend.error(
                    f"Elasticsearch health check returned concerning status: {cluster_status}"
                )
        except Exception as es_error:
            health_status["components"]["elasticsearch"] = {
                "status": "Disconnected",
                "message": str(es_error),
            }
            system_healthy = False
            Backend.error(
                f"Elasticsearch connectivity failure: {str(es_error)}, traceback: {traceback.format_exc()}"
            )

        # Determine final health status
        if system_healthy:
            return Response(health_status, status=200)
        else:
            health_status["status"] = "Unhealthy"
            return Response(health_status, status=503)

    except Exception as e:
        Backend.error(
            f"Health check execution failed: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return Response(
            {"status": "Unhealthy", "message": "Health check execution failed"},
            status=503,
        )


