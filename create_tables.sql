-- Create policy_templates table
CREATE TABLE policy_templates (
    id SERIAL NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    template_id VARCHAR(50) NOT NULL, 
    policy_text TEXT NOT NULL, 
    factors_json JSONB NOT NULL, 
    description TEXT, 
    category VARCHAR(50), 
    PRIMARY KEY (id), 
    UNIQUE (template_id)
);

COMMENT ON TABLE policy_templates IS 'Stores predefined policy templates for creating client-specific billing policies';

CREATE INDEX ix_policy_templates_template_id ON policy_templates (template_id);
CREATE INDEX ix_policy_templates_category ON policy_templates (category);

-- Create client_policies table
CREATE TABLE client_policies (
    id SERIAL NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    client_id VARCHAR(100) NOT NULL, 
    policy_text TEXT NOT NULL, 
    factors_json JSONB NOT NULL, 
    version INTEGER NOT NULL, 
    policy_history JSONB, 
    active BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (client_id)
);

COMMENT ON TABLE client_policies IS 'Stores client-specific billing policies and MCP formulas';

CREATE INDEX idx_client_policies_client_id ON client_policies (client_id);
CREATE INDEX idx_client_policies_active ON client_policies (active);
CREATE INDEX idx_client_policies_version ON client_policies (version);

-- Create interpreted_rules table
CREATE TABLE interpreted_rules (
    id SERIAL NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    client_id VARCHAR(100) NOT NULL, 
    policy_version INTEGER NOT NULL, 
    parsed_rules JSONB NOT NULL, 
    last_interpreted TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    confidence_score NUMERIC(3, 2), 
    validation_status VARCHAR(20) NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(client_id) REFERENCES client_policies (client_id) ON DELETE CASCADE
);

COMMENT ON TABLE interpreted_rules IS 'Stores MCP-interpreted billing rules from client policies';

CREATE INDEX idx_interpreted_rules_client_id ON interpreted_rules (client_id);
CREATE INDEX idx_interpreted_rules_policy_version ON interpreted_rules (policy_version);
CREATE INDEX idx_interpreted_rules_validation_status ON interpreted_rules (validation_status);
CREATE INDEX idx_interpreted_rules_last_interpreted ON interpreted_rules (last_interpreted);

-- Create invoice_previews table
CREATE TABLE invoice_previews (
    id SERIAL NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    preview_id VARCHAR(100) NOT NULL, 
    client_id VARCHAR(100) NOT NULL, 
    interpreted_rule_id INTEGER, 
    invoice_date DATE NOT NULL, 
    due_date DATE, 
    status VARCHAR(20) NOT NULL, 
    line_items JSONB NOT NULL, 
    calculation_details JSONB, 
    applied_policy JSONB, 
    subtotal NUMERIC(10, 2) NOT NULL, 
    discount_amount NUMERIC(10, 2), 
    tax_amount NUMERIC(10, 2), 
    total_amount NUMERIC(10, 2) NOT NULL, 
    approved_by VARCHAR(100), 
    approved_at TIMESTAMP WITH TIME ZONE, 
    approval_notes TEXT, 
    quickbooks_invoice_id VARCHAR(100), 
    sent_to_quickbooks_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(client_id) REFERENCES client_policies (client_id) ON DELETE CASCADE, 
    FOREIGN KEY(interpreted_rule_id) REFERENCES interpreted_rules (id) ON DELETE SET NULL, 
    UNIQUE (preview_id)
);

COMMENT ON TABLE invoice_previews IS 'Stores invoice previews before they are sent to QuickBooks';

CREATE INDEX idx_invoice_previews_preview_id ON invoice_previews (preview_id);
CREATE INDEX idx_invoice_previews_client_id ON invoice_previews (client_id);
CREATE INDEX idx_invoice_previews_status ON invoice_previews (status);
CREATE INDEX idx_invoice_previews_invoice_date ON invoice_previews (invoice_date);
CREATE INDEX idx_invoice_previews_due_date ON invoice_previews (due_date);
CREATE INDEX idx_invoice_previews_approved_by ON invoice_previews (approved_by);
CREATE INDEX idx_invoice_previews_quickbooks_invoice_id ON invoice_previews (quickbooks_invoice_id);

-- Create GIN indexes for JSONB columns
CREATE INDEX idx_policy_templates_factors_json_gin ON policy_templates USING gin (factors_json);
CREATE INDEX idx_client_policies_factors_json_gin ON client_policies USING gin (factors_json);
CREATE INDEX idx_client_policies_policy_history_gin ON client_policies USING gin (policy_history);
CREATE INDEX idx_interpreted_rules_parsed_rules_gin ON interpreted_rules USING gin (parsed_rules);
CREATE INDEX idx_invoice_previews_line_items_gin ON invoice_previews USING gin (line_items);
CREATE INDEX idx_invoice_previews_calculation_details_gin ON invoice_previews USING gin (calculation_details);
CREATE INDEX idx_invoice_previews_applied_policy_gin ON invoice_previews USING gin (applied_policy);

-- Insert version record
INSERT INTO alembic_version (version_num) VALUES ('0001'); 