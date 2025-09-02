"""
RemoteDataReader - Componente para leer datos de la base de datos remota
"""

import logging
from typing import Any, Dict, List, Optional

import psycopg2
import psycopg2.extras

from config import REMOTE_DB_CONFIG

logger = logging.getLogger(__name__)


class RemoteDataReader:
    """
    Clase para leer datos de la base de datos remota
    """

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or REMOTE_DB_CONFIG
        self.connection = None
        self._test_connection()

    def _test_connection(self) -> bool:
        """Prueba la conexión a la BD remota"""
        try:
            conn = psycopg2.connect(**self.config)
            conn.close()
            logger.info("✅ Conexión a BD remota exitosa")
            return True
        except Exception as e:
            logger.error(f"❌ Error conectando a BD remota: {e}")
            return False

    def connect(self) -> Optional[psycopg2.extensions.connection]:
        """Establece conexión a la BD remota"""
        try:
            self.connection = psycopg2.connect(**self.config)
            return self.connection
        except Exception as e:
            logger.error(f"Error conectando a BD remota: {e}")
            return None

    def disconnect(self):
        """Cierra la conexión a la BD remota"""
        if self.connection:
            self.connection.close()
            self.connection = None

    def get_entities(self) -> List[str]:
        """
        Obtiene lista de entidades disponibles en la BD remota

        Returns:
            List[str]: Lista de entity_ids únicos
        """
        query = """
        SELECT DISTINCT entity_id 
        FROM transactions 
        WHERE entity_id IS NOT NULL 
        ORDER BY entity_id
        """

        try:
            conn = self.connect()
            if not conn:
                return []

            with conn.cursor() as cur:
                cur.execute(query)
                entities = [row[0] for row in cur.fetchall()]
                logger.info(f"Encontradas {len(entities)} entidades en BD remota")
                return entities

        except Exception as e:
            logger.error(f"Error obteniendo entidades: {e}")
            return []
        finally:
            self.disconnect()

    def get_transactions(
        self, entity_id: str, start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """
        Lee transacciones de la BD remota para una entidad y período específico

        Args:
            entity_id: ID de la entidad
            start_date: Fecha de inicio (YYYY-MM-DD)
            end_date: Fecha de fin (YYYY-MM-DD)

        Returns:
            List[Dict]: Lista de transacciones
        """
        # Query base - ajustar según la estructura real de la BD remota
        query = """
        SELECT 
            transaction_id,
            entity_id,
            transaction_date,
            description,
            amount,
            currency,
            category,
            metadata,
            created_at,
            updated_at
        FROM transactions 
        WHERE entity_id = %s 
        AND transaction_date BETWEEN %s AND %s
        ORDER BY transaction_date, transaction_id
        """

        try:
            conn = self.connect()
            if not conn:
                return []

            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query, (entity_id, start_date, end_date))
                transactions = cur.fetchall()

                # Convertir a lista de diccionarios
                result = []
                for row in transactions:
                    transaction = dict(row)
                    # Convertir fechas a string si es necesario
                    if transaction.get("transaction_date"):
                        transaction["transaction_date"] = transaction[
                            "transaction_date"
                        ].isoformat()
                    if transaction.get("created_at"):
                        transaction["created_at"] = transaction[
                            "created_at"
                        ].isoformat()
                    if transaction.get("updated_at"):
                        transaction["updated_at"] = transaction[
                            "updated_at"
                        ].isoformat()

                    result.append(transaction)

                logger.info(
                    f"Leídas {len(result)} transacciones para entidad {entity_id} del {start_date} al {end_date}"
                )
                return result

        except Exception as e:
            logger.error(f"Error leyendo transacciones para {entity_id}: {e}")
            return []
        finally:
            self.disconnect()

    def get_transaction_summary(
        self, entity_id: str, start_date: str, end_date: str
    ) -> Dict[str, Any]:
        """
        Obtiene un resumen de transacciones para una entidad y período

        Args:
            entity_id: ID de la entidad
            start_date: Fecha de inicio
            end_date: Fecha de fin

        Returns:
            Dict: Resumen de transacciones
        """
        query = """
        SELECT 
            COUNT(*) as total_transactions,
            SUM(amount) as total_amount,
            COUNT(DISTINCT category) as unique_categories,
            MIN(transaction_date) as first_transaction,
            MAX(transaction_date) as last_transaction,
            AVG(amount) as average_amount
        FROM transactions 
        WHERE entity_id = %s 
        AND transaction_date BETWEEN %s AND %s
        """

        try:
            conn = self.connect()
            if not conn:
                return {}

            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query, (entity_id, start_date, end_date))
                summary = cur.fetchone()

                if summary:
                    result = dict(summary)
                    # Convertir fechas a string
                    if result.get("first_transaction"):
                        result["first_transaction"] = result[
                            "first_transaction"
                        ].isoformat()
                    if result.get("last_transaction"):
                        result["last_transaction"] = result[
                            "last_transaction"
                        ].isoformat()

                    return result
                return {}

        except Exception as e:
            logger.error(f"Error obteniendo resumen para {entity_id}: {e}")
            return {}
        finally:
            self.disconnect()

    def get_categories_by_entity(
        self, entity_id: str, start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """
        Obtiene el desglose por categorías para una entidad

        Args:
            entity_id: ID de la entidad
            start_date: Fecha de inicio
            end_date: Fecha de fin

        Returns:
            List[Dict]: Desglose por categorías
        """
        query = """
        SELECT 
            category,
            COUNT(*) as transaction_count,
            SUM(amount) as total_amount,
            AVG(amount) as average_amount
        FROM transactions 
        WHERE entity_id = %s 
        AND transaction_date BETWEEN %s AND %s
        GROUP BY category
        ORDER BY total_amount DESC
        """

        try:
            conn = self.connect()
            if not conn:
                return []

            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query, (entity_id, start_date, end_date))
                categories = cur.fetchall()

                return [dict(cat) for cat in categories]

        except Exception as e:
            logger.error(f"Error obteniendo categorías para {entity_id}: {e}")
            return []
        finally:
            self.disconnect()

    def get_available_periods(self, entity_id: str) -> List[Dict[str, str]]:
        """
        Obtiene los períodos disponibles para una entidad

        Args:
            entity_id: ID de la entidad

        Returns:
            List[Dict]: Lista de períodos disponibles
        """
        query = """
        SELECT 
            DATE_TRUNC('month', transaction_date) as period_start,
            DATE_TRUNC('month', transaction_date) + INTERVAL '1 month - 1 day' as period_end
        FROM transactions 
        WHERE entity_id = %s 
        GROUP BY DATE_TRUNC('month', transaction_date)
        ORDER BY period_start DESC
        """

        try:
            conn = self.connect()
            if not conn:
                return []

            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query, (entity_id,))
                periods = cur.fetchall()

                result = []
                for period in periods:
                    result.append(
                        {
                            "start": period["period_start"].strftime("%Y-%m-%d"),
                            "end": period["period_end"].strftime("%Y-%m-%d"),
                            "month": period["period_start"].strftime("%Y-%m"),
                        }
                    )

                return result

        except Exception as e:
            logger.error(f"Error obteniendo períodos para {entity_id}: {e}")
            return []
        finally:
            self.disconnect()


def test_remote_connection():
    """Función de prueba para verificar la conexión remota"""
    reader = RemoteDataReader()

    print("=== Test Remote Database Connection ===")

    # Probar conexión
    if reader._test_connection():
        print("✅ Conexión exitosa")

        # Obtener entidades
        entities = reader.get_entities()
        print(f"📊 Entidades encontradas: {len(entities)}")
        if entities:
            print(f"   Primera entidad: {entities[0]}")

            # Probar obtener transacciones para la primera entidad
            if len(entities) > 0:
                entity_id = entities[0]
                periods = reader.get_available_periods(entity_id)
                if periods:
                    period = periods[0]
                    transactions = reader.get_transactions(
                        entity_id, period["start"], period["end"]
                    )
                    print(
                        f"📈 Transacciones para {entity_id} en {period['month']}: {len(transactions)}"
                    )

                    # Obtener resumen
                    summary = reader.get_transaction_summary(
                        entity_id, period["start"], period["end"]
                    )
                    print(f"💰 Resumen: {summary}")
    else:
        print("❌ Error de conexión")

    print("=====================================")


if __name__ == "__main__":
    test_remote_connection()
