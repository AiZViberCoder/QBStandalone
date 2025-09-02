-- QBStandalone Database Setup Script
-- Ejecutar como: PGPASSWORD=uflow_password psql -h localhost -U uflow_user -d uflow_db -f setup_database.sql

-- Tabla para totales procesados
CREATE TABLE IF NOT EXISTS processed_totals (
    id SERIAL PRIMARY KEY,
    entity_id VARCHAR(100) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    total_amount DECIMAL(12,2) NOT NULL,
    category_breakdown JSONB,
    mcp_rules_applied JSONB,
    quickbooks_invoice_id VARCHAR(100),
    status VARCHAR(20) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(entity_id, period_start)
);

-- Tabla para reglas de entidades
CREATE TABLE IF NOT EXISTS entity_rules (
    id SERIAL PRIMARY KEY,
    entity_id VARCHAR(100) NOT NULL,
    rule_name VARCHAR(100) NOT NULL,
    rule_config JSONB NOT NULL,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Tabla para invoices de QuickBooks
CREATE TABLE IF NOT EXISTS quickbooks_invoices (
    id SERIAL PRIMARY KEY,
    quickbooks_id VARCHAR(100) UNIQUE NOT NULL,
    entity_id VARCHAR(100) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    total_amount DECIMAL(12,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'draft',
    invoice_data JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Tabla para credenciales de QuickBooks (ya existe, pero la documentamos)
-- CREATE TABLE IF NOT EXISTS quickbooks_credentials (
--     id SERIAL PRIMARY KEY,
--     client_id VARCHAR(255) NOT NULL,
--     client_secret VARCHAR(255) NOT NULL,
--     access_token TEXT,
--     refresh_token TEXT,
--     token_expires_at TIMESTAMP,
--     realm_id VARCHAR(100),
--     environment VARCHAR(20) DEFAULT 'development',
--     is_active BOOLEAN DEFAULT true,
--     created_at TIMESTAMP DEFAULT NOW(),
--     updated_at TIMESTAMP DEFAULT NOW()
-- );

-- Tabla para logs de procesamiento
CREATE TABLE IF NOT EXISTS processing_logs (
    id SERIAL PRIMARY KEY,
    entity_id VARCHAR(100),
    period_start DATE,
    period_end DATE,
    operation VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL,
    message TEXT,
    details JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Tabla para configuración de entidades
CREATE TABLE IF NOT EXISTS entity_config (
    id SERIAL PRIMARY KEY,
    entity_id VARCHAR(100) UNIQUE NOT NULL,
    entity_name VARCHAR(255),
    quickbooks_customer_id VARCHAR(100),
    processing_enabled BOOLEAN DEFAULT true,
    invoice_frequency VARCHAR(20) DEFAULT 'monthly', -- daily, weekly, monthly, quarterly
    last_processed_date DATE,
    config_data JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Índices para mejorar performance
CREATE INDEX IF NOT EXISTS idx_processed_totals_entity_period ON processed_totals(entity_id, period_start);
CREATE INDEX IF NOT EXISTS idx_processed_totals_status ON processed_totals(status);
CREATE INDEX IF NOT EXISTS idx_entity_rules_entity ON entity_rules(entity_id);
CREATE INDEX IF NOT EXISTS idx_entity_rules_active ON entity_rules(is_active);
CREATE INDEX IF NOT EXISTS idx_quickbooks_invoices_entity ON quickbooks_invoices(entity_id);
CREATE INDEX IF NOT EXISTS idx_quickbooks_invoices_status ON quickbooks_invoices(status);
CREATE INDEX IF NOT EXISTS idx_processing_logs_entity ON processing_logs(entity_id);
CREATE INDEX IF NOT EXISTS idx_processing_logs_created ON processing_logs(created_at);

-- Insertar datos de ejemplo para testing (opcional)
INSERT INTO entity_config (entity_id, entity_name, processing_enabled, invoice_frequency) 
VALUES 
    ('CLIENT_A', 'Cliente A', true, 'monthly'),
    ('CLIENT_B', 'Cliente B', true, 'monthly'),
    ('CLIENT_C', 'Cliente C', true, 'monthly')
ON CONFLICT (entity_id) DO NOTHING;

-- Insertar reglas de ejemplo
INSERT INTO entity_rules (entity_id, rule_name, rule_config) 
VALUES 
    ('CLIENT_A', 'default_rules', '{"min_amount": 100, "categories": ["services", "consulting"], "tax_rate": 0.21}'),
    ('CLIENT_B', 'default_rules', '{"min_amount": 50, "categories": ["maintenance", "support"], "tax_rate": 0.21}'),
    ('CLIENT_C', 'default_rules', '{"min_amount": 200, "categories": ["implementation", "training"], "tax_rate": 0.21}')
ON CONFLICT DO NOTHING;

-- Crear función para actualizar updated_at automáticamente
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Crear triggers para updated_at
CREATE TRIGGER update_processed_totals_updated_at BEFORE UPDATE ON processed_totals FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_entity_rules_updated_at BEFORE UPDATE ON entity_rules FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_quickbooks_invoices_updated_at BEFORE UPDATE ON quickbooks_invoices FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_entity_config_updated_at BEFORE UPDATE ON entity_config FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Crear vistas útiles
CREATE OR REPLACE VIEW pending_invoices AS
SELECT 
    pt.entity_id,
    ec.entity_name,
    pt.period_start,
    pt.period_end,
    pt.total_amount,
    pt.category_breakdown,
    pt.created_at as processed_at
FROM processed_totals pt
LEFT JOIN entity_config ec ON pt.entity_id = ec.entity_id
WHERE pt.status = 'pending'
ORDER BY pt.created_at DESC;

CREATE OR REPLACE VIEW processing_summary AS
SELECT 
    entity_id,
    COUNT(*) as total_periods,
    SUM(total_amount) as total_processed,
    COUNT(CASE WHEN status = 'pending' THEN 1 END) as pending_invoices,
    COUNT(CASE WHEN status = 'invoiced' THEN 1 END) as completed_invoices,
    MAX(created_at) as last_processed
FROM processed_totals
GROUP BY entity_id
ORDER BY last_processed DESC;

-- Comentarios en las tablas
COMMENT ON TABLE processed_totals IS 'Totales procesados por entidad y período';
COMMENT ON TABLE entity_rules IS 'Reglas de procesamiento específicas por entidad';
COMMENT ON TABLE quickbooks_invoices IS 'Invoices creados en QuickBooks';
COMMENT ON TABLE processing_logs IS 'Logs de procesamiento para auditoría';
COMMENT ON TABLE entity_config IS 'Configuración de entidades para procesamiento';

-- Verificar que las tablas se crearon correctamente
SELECT 
    table_name, 
    column_name, 
    data_type 
FROM information_schema.columns 
WHERE table_schema = 'public' 
AND table_name IN ('processed_totals', 'entity_rules', 'quickbooks_invoices', 'processing_logs', 'entity_config')
ORDER BY table_name, ordinal_position; 