-- Create quickbooks_credentials table
CREATE TABLE quickbooks_credentials (
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    client_id VARCHAR(255) NOT NULL,
    client_secret VARCHAR(255) NOT NULL,
    environment VARCHAR(20) NOT NULL DEFAULT 'sandbox',
    redirect_uri VARCHAR(500),
    scope VARCHAR(255) DEFAULT 'com.intuit.quickbooks.accounting',
    is_active BOOLEAN DEFAULT true,
    notes TEXT,
    PRIMARY KEY (id)
);

COMMENT ON TABLE quickbooks_credentials IS 'Stores QuickBooks OAuth2 credentials for API access';
COMMENT ON COLUMN quickbooks_credentials.client_id IS 'QuickBooks OAuth2 Client ID';
COMMENT ON COLUMN quickbooks_credentials.client_secret IS 'QuickBooks OAuth2 Client Secret';
COMMENT ON COLUMN quickbooks_credentials.environment IS 'QuickBooks environment (sandbox/production)';
COMMENT ON COLUMN quickbooks_credentials.redirect_uri IS 'OAuth2 redirect URI';
COMMENT ON COLUMN quickbooks_credentials.scope IS 'OAuth2 scope for API access';
COMMENT ON COLUMN quickbooks_credentials.is_active IS 'Whether these credentials are currently active';

-- Create indexes
CREATE INDEX idx_quickbooks_credentials_environment ON quickbooks_credentials (environment);
CREATE INDEX idx_quickbooks_credentials_is_active ON quickbooks_credentials (is_active);

-- Insert the provided QuickBooks credentials
INSERT INTO quickbooks_credentials (
    client_id, 
    client_secret, 
    environment, 
    redirect_uri, 
    scope, 
    is_active, 
    notes
) VALUES (
    'ABaLHNGPaB7j22N5xWR6Np2KmzSL5EU94iJQtT8oebOk1Q61TQ',
    'LKHFqD2h4qQ168fIusoX1Iwr9wFNLyMuYlbcDUrB',
    'sandbox',
    'http://10.1.1.129/api/invoicing/oauth/callback',
    'com.intuit.quickbooks.accounting',
    true,
    'QuickBooks sandbox credentials for QBStandalone project'
); 