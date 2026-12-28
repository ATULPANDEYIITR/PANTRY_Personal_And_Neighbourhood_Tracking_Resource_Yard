CREATE TABLE IF NOT EXISTS pantry_items (
    id TEXT PRIMARY KEY,
    household_id TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT,
    quantity REAL NOT NULL CHECK (quantity >= 0),
    unit TEXT NOT NULL,
    low_stock_threshold REAL NOT NULL DEFAULT 0 CHECK (low_stock_threshold >= 0),
    expires_on TEXT,
    location TEXT,
    unit_cost REAL NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_household_name ON pantry_items(household_id, name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_items_household_expiry ON pantry_items(household_id, expires_on);
CREATE INDEX IF NOT EXISTS idx_items_household_quantity ON pantry_items(household_id, quantity, low_stock_threshold);

CREATE TABLE IF NOT EXISTS inventory_events (
    id TEXT PRIMARY KEY,
    item_id TEXT NOT NULL REFERENCES pantry_items(id) ON DELETE RESTRICT,
    household_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('stocked','consumed','wasted','adjusted','share_reserved','share_released','share_received')),
    quantity_delta REAL NOT NULL,
    unit TEXT NOT NULL,
    unit_cost REAL NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    note TEXT,
    actor_id TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inventory_events_household_time ON inventory_events(household_id, created_at);
CREATE INDEX IF NOT EXISTS idx_inventory_events_item_time ON inventory_events(item_id, created_at);

CREATE TABLE IF NOT EXISTS share_listings (
    id TEXT PRIMARY KEY,
    item_id TEXT NOT NULL REFERENCES pantry_items(id) ON DELETE RESTRICT,
    household_id TEXT NOT NULL,
    item_name TEXT NOT NULL,
    quantity REAL NOT NULL CHECK (quantity > 0),
    unit TEXT NOT NULL,
    pickup_area TEXT NOT NULL,
    notes TEXT,
    status TEXT NOT NULL CHECK (status IN ('open','reserved','fulfilled','withdrawn')),
    claimed_by_household_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_share_status_time ON share_listings(status, created_at);
CREATE INDEX IF NOT EXISTS idx_share_household_status ON share_listings(household_id, status);

CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    household_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_household_time ON audit_events(household_id, created_at);
