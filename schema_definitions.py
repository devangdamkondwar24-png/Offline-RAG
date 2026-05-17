"""
schema_definitions.py
=====================
Central registry for the Professional Services Star Schema.
Contains:
  - TABLE_DESCRIPTIONS : semantic descriptions for all 80 tables
  - JOIN_RELATIONSHIPS : all fact → dim FK mappings for the join graph
  - ENTITY_VALUE_COLUMNS: low-cardinality dim columns to seed into the
                          entity-resolution vector store
"""

# ---------------------------------------------------------------------------
# TABLE DESCRIPTIONS
# ---------------------------------------------------------------------------
TABLE_DESCRIPTIONS = {
    # ── FACT TABLES ──────────────────────────────────────────────────────────
    "fact_revenue": (
        "Central revenue ledger for the consulting firm. Tracks gross revenue, "
        "net revenue, discounts, and tax amounts per client engagement, broken "
        "down by service line, industry, currency, office location, partner, and manager."
    ),
    "fact_project_delivery": (
        "Project delivery performance tracking. Records planned vs actual hours, "
        "completion percentage, delivery phase, milestone (task), priority, manager, "
        "and engagement for each project delivery activity."
    ),
    "fact_expense": (
        "Employee expense reimbursement ledger. Captures amounts, reimbursed amounts, "
        "expense types, travel types, cost centres, projects, currencies, and approval status."
    ),
    "fact_timesheet": (
        "Employee timesheet and billing records. Stores hours worked, billable hours, "
        "non-billable hours, linked to employees, projects, engagements, tasks, and billing rates."
    ),
    "fact_budget": (
        "Project and cost-centre budgeting. Records approved and planned budget amounts "
        "per project, budget version, account, cost centre, profit centre, and currency."
    ),
    "fact_forecast": (
        "Financial forecasting fact table. Stores forecast amounts and forecast margins "
        "per project, scenario, forecast version, account, cost centre, and currency."
    ),
    "fact_invoice": (
        "Invoice and billing fact table. Tracks invoice amounts, paid amounts, outstanding "
        "balances per client, engagement, contract, payment method, and currency."
    ),
    "fact_payment": (
        "Payment receipts and settlements. Captures payment amounts, tax amounts, "
        "payment method, currency, legal entity, and tax type per client invoice."
    ),
    "fact_contract": (
        "Contract value and pipeline tracking. Records contract values, remaining values "
        "per client, legal entity, service line, partner, and currency."
    ),
    "fact_sales_pipeline": (
        "Sales pipeline and opportunity tracking. Captures expected revenue, weighted "
        "revenue per client opportunity, campaign, lead source, channel, and market."
    ),
    "fact_client_interaction": (
        "Client relationship and meeting interactions. Tracks interaction duration, "
        "follow-up counts, meeting types, channels, client contacts, and employees."
    ),
    "fact_utilization": (
        "Resource utilization and capacity tracking. Stores available hours, utilized "
        "hours, utilization percentage per employee, resource pool, utilization band, "
        "service line, and office."
    ),
    "fact_training": (
        "Employee training completion and scoring. Records hours completed, training "
        "scores per employee, training program, certification, skill, and job role."
    ),
    "fact_recruitment": (
        "Recruitment pipeline and talent acquisition. Captures days in stage, offer "
        "amounts per candidate, job role, recruitment stage, office, and service line."
    ),
    "fact_risk_assessment": (
        "Enterprise risk assessment and control scoring. Tracks inherent risk scores, "
        "residual risk scores, control scores per client, risk category, process, "
        "system, asset, and compliance rule."
    ),
    "fact_audit_testing": (
        "Internal audit testing results. Records samples tested, exceptions found, "
        "control effectiveness scores per client, engagement, audit area, control, "
        "process, risk category, and finding."
    ),
    "fact_data_quality": (
        "Data quality monitoring and rule validation. Stores records checked, records "
        "failed, quality scores per data domain, data quality rule, system, application, "
        "report, and dashboard."
    ),
    "fact_issue_management": (
        "Issue and finding management tracking. Records days open, estimated loss, "
        "actual loss per client, engagement, issue, finding, remediation action, and priority."
    ),
    "fact_sla_performance": (
        "SLA compliance and service desk performance. Captures ticket counts, breached "
        "counts, average resolution hours per ticket, incident, change request, SLA, "
        "priority, and system."
    ),
    "fact_security_event": (
        "Cybersecurity event and risk monitoring. Tracks event counts, risk scores "
        "per system, application, security event type, user role, access group, and incident."
    ),

    # ── DIMENSION TABLES ─────────────────────────────────────────────────────
    "dim_date": (
        "Date dimension. Full calendar hierarchy including day, month, month name, "
        "quarter, year, and weekend flag."
    ),
    "dim_client": (
        "Client master dimension. Contains client name, industry vertical, client segment, "
        "country, geographic region, and risk rating."
    ),
    "dim_engagement": (
        "Engagement dimension. Describes consulting engagement codes, types, service lines, "
        "engagement status (Active, Completed, etc.), and date ranges."
    ),
    "dim_project": (
        "Project dimension. Covers project name, type, delivery model, status, and priority."
    ),
    "dim_employee": (
        "Employee master dimension. Contains employee name, grade, role, department, "
        "office location, and employment type."
    ),
    "dim_manager": (
        "Manager dimension. Senior staff leading engagements and projects — includes "
        "manager name, grade, department, and office location."
    ),
    "dim_partner": (
        "Partner dimension. Senior partners responsible for client relationships — "
        "includes partner name, region, service line, and grade."
    ),
    "dim_service_line": (
        "Service line dimension. Consulting service lines such as Assurance, Tax, "
        "Consulting, Technology Risk, Strategy and Transactions, and Data Analytics."
    ),
    "dim_industry": (
        "Industry vertical dimension. Maps industry IDs to industry names, sectors, "
        "and industry groups."
    ),
    "dim_country": (
        "Country reference dimension. Includes country name, continent, currency, "
        "and tax region."
    ),
    "dim_currency": (
        "Currency dimension. Contains currency codes, names, and exchange rates to USD."
    ),
    "dim_location": (
        "Office location dimension. Maps office IDs to city, state, country, and region."
    ),
    "dim_cost_center": (
        "Cost centre dimension. Contains cost centre codes, names, and owners for "
        "internal financial tracking."
    ),
    "dim_profit_center": (
        "Profit centre dimension. Maps profit centre codes, names, and regions for "
        "profitability analysis."
    ),
    "dim_legal_entity": (
        "Legal entity dimension. Contains entity names, registration countries, and "
        "entity types for inter-company and jurisdictional reporting."
    ),
    "dim_vendor": (
        "Vendor and supplier dimension. Contains vendor names, categories, countries, "
        "and risk ratings."
    ),
    "dim_product": (
        "Product and solution dimension. Maps product IDs to product names, families, "
        "and categories sold or delivered to clients."
    ),
    "dim_solution": (
        "Solution dimension. Specific consulting solutions offered — includes solution "
        "name, area, and type."
    ),
    "dim_channel": (
        "Sales and delivery channel dimension. Contains channel names, types, and owners."
    ),
    "dim_market": (
        "Market dimension. Maps market IDs to market names, regions, and maturity levels."
    ),
    "dim_customer_segment": (
        "Customer segmentation dimension. Categorises clients by segment name, type, "
        "and segment value tier."
    ),
    "dim_lead_source": (
        "Sales lead source dimension. Tracks source names, types, and quality for "
        "pipeline attribution."
    ),
    "dim_contract": (
        "Contract dimension. Contract reference data including contract number, type, "
        "status, and billing model."
    ),
    "dim_invoice": (
        "Invoice reference dimension. Invoice metadata including invoice number, status, "
        "payment terms, and invoice type."
    ),
    "dim_payment_method": (
        "Payment method dimension. Describes payment methods, channels, and settlement "
        "types used in client payments."
    ),
    "dim_tax_type": (
        "Tax type dimension. Tax categories, types, and applicable tax rates."
    ),
    "dim_job_role": (
        "Job role dimension. Employee job titles, job families, and job levels for "
        "HR and resource planning."
    ),
    "dim_skill": (
        "Skill dimension. Technical and professional skills with categories and levels."
    ),
    "dim_training": (
        "Training programme dimension. Corporate training catalogue — training names, "
        "categories, mandatory flags, and delivery modes."
    ),
    "dim_leave_type": (
        "Leave type dimension. Categories of employee leave — paid, unpaid, sick, "
        "casual, etc."
    ),
    "dim_kpi": (
        "KPI dimension. Key performance indicators with categories and target values "
        "for management reporting."
    ),
    "dim_metric": (
        "Metric dimension. Quantitative metrics used in dashboards and performance "
        "reporting — includes metric type and unit."
    ),
    "dim_dashboard": (
        "Dashboard dimension. BI dashboard registry with dashboard names, domains, "
        "and refresh frequencies."
    ),
    "dim_forecast_version": (
        "Forecast version dimension. Named forecast scenarios and cycles — e.g., "
        "Base Case, Upside, Downside."
    ),
    "dim_scenario": (
        "Scenario dimension. Business scenarios used in forecasting — name, type, "
        "and status."
    ),
    "dim_change_request": (
        "Change request dimension. IT and process change requests with CR numbers, "
        "types, and approval status."
    ),
    "dim_task": (
        "Task and milestone dimension. Work breakdown structure tasks — task name, "
        "type, and priority. Also used as milestone reference in project delivery."
    ),
    "dim_ticket": (
        "IT service desk ticket dimension. Ticket numbers, types, priorities, and "
        "statuses for service management."
    ),
    "dim_incident": (
        "IT incident dimension. Incident reference data with incident numbers, types, "
        "severities, and statuses."
    ),
    "dim_sla": (
        "SLA dimension. Service Level Agreement definitions — SLA names, categories, "
        "and target resolution hours."
    ),
    "dim_priority": (
        "Priority dimension. Priority levels (Low, Medium, High, Critical) with SLA "
        "multipliers for service management."
    ),
    "dim_system": (
        "IT system dimension. Enterprise systems and applications — system names, types, "
        "hosting models (cloud/on-prem), and criticality."
    ),
    "dim_process": (
        "Business process dimension. Core business processes — process names, owners, "
        "and categories for risk and audit mapping."
    ),
    "dim_data_domain": (
        "Data domain dimension. Enterprise data domains with data owners and sensitivity "
        "levels for data governance."
    ),
    "dim_data_quality_rule": (
        "Data quality rule dimension. DQ rule definitions — rule names, types, and "
        "severity levels for data governance."
    ),
    "dim_compliance_rule": (
        "Compliance rule dimension. Regulatory compliance rules — rule names, regulations "
        "(GDPR, SOX, etc.), and compliance domains."
    ),
    "dim_control": (
        "Internal control dimension. Control names, types, frequencies, and owners for "
        "audit and risk management."
    ),
    "dim_policy": (
        "Policy dimension. Corporate policies — policy names, domains, and owners."
    ),
    "dim_finding": (
        "Audit finding dimension. Finding titles, categories, and ratings (High, Medium, "
        "Low) from internal and external audits."
    ),
    "dim_remediation": (
        "Remediation action dimension. Remediation actions, owners, and statuses for "
        "addressing audit findings and issues."
    ),
    "dim_security_event": (
        "Security event type dimension. Types, sources, and severity levels of "
        "cybersecurity events monitored."
    ),
    "dim_delivery_phase": (
        "Project delivery phase dimension. Named phases in a project lifecycle — "
        "phase name, order, and status."
    ),
    "dim_utilization_band": (
        "Utilization band dimension. Resource utilization percentage bands — e.g., "
        "0-50%, 50-75%, 75-100%."
    ),
    "dim_user_role": (
        "User role dimension. IT system user roles — role names, access levels, and "
        "role domains for security reporting."
    ),
    "dim_meeting_type": (
        "Meeting type dimension. Types of client meetings — mode (in-person, virtual) "
        "and category."
    ),
    "dim_document_type": (
        "Document type dimension. Categories of business documents with retention "
        "year policies."
    ),
    "dim_expense_type": (
        "Expense type dimension. Categories of employee expenses — type, category, "
        "and reimbursable flag."
    ),
    "dim_travel_type": (
        "Travel type dimension. Business travel categories — travel type, class "
        "(economy/business), and policy group."
    ),
    "dim_recruitment_stage": (
        "Recruitment stage dimension. Stages in the hiring funnel — stage name, "
        "order, and category."
    ),
    "dim_client_contact": (
        "Client contact dimension. Key contact persons at client organisations — "
        "contact name, role, and department."
    ),
}

# ---------------------------------------------------------------------------
# JOIN RELATIONSHIPS  (fact_table, fact_fk, dim_table, dim_pk)
# ---------------------------------------------------------------------------
JOIN_RELATIONSHIPS = [
    # fact_revenue
    ("fact_revenue", "date_id",        "dim_date",         "date_id"),
    ("fact_revenue", "client_id",      "dim_client",       "client_id"),
    ("fact_revenue", "engagement_id",  "dim_engagement",   "engagement_id"),
    ("fact_revenue", "service_line_id","dim_service_line", "service_line_id"),
    ("fact_revenue", "industry_id",    "dim_industry",     "industry_id"),
    ("fact_revenue", "currency_id",    "dim_currency",     "currency_id"),
    ("fact_revenue", "office_id",      "dim_location",     "location_id"),
    ("fact_revenue", "partner_id",     "dim_partner",      "partner_id"),
    ("fact_revenue", "manager_id",     "dim_manager",      "manager_id"),

    # fact_project_delivery
    ("fact_project_delivery", "date_id",          "dim_date",          "date_id"),
    ("fact_project_delivery", "project_id",       "dim_project",       "project_id"),
    ("fact_project_delivery", "engagement_id",    "dim_engagement",    "engagement_id"),
    ("fact_project_delivery", "delivery_phase_id","dim_delivery_phase","delivery_phase_id"),
    ("fact_project_delivery", "milestone_id",     "dim_task",          "task_id"),
    ("fact_project_delivery", "manager_id",       "dim_manager",       "manager_id"),
    ("fact_project_delivery", "priority_id",      "dim_priority",      "priority_id"),

    # fact_expense
    ("fact_expense", "date_id",             "dim_date",          "date_id"),
    ("fact_expense", "employee_id",         "dim_employee",      "employee_id"),
    ("fact_expense", "project_id",          "dim_project",       "project_id"),
    ("fact_expense", "expense_type_id",     "dim_expense_type",  "expense_type_id"),
    ("fact_expense", "travel_type_id",      "dim_travel_type",   "travel_type_id"),
    ("fact_expense", "currency_id",         "dim_currency",      "currency_id"),
    ("fact_expense", "cost_center_id",      "dim_cost_center",   "cost_center_id"),

    # fact_timesheet
    ("fact_timesheet", "date_id",        "dim_date",       "date_id"),
    ("fact_timesheet", "employee_id",    "dim_employee",   "employee_id"),
    ("fact_timesheet", "project_id",     "dim_project",    "project_id"),
    ("fact_timesheet", "engagement_id",  "dim_engagement", "engagement_id"),
    ("fact_timesheet", "task_id",        "dim_task",       "task_id"),

    # fact_budget
    ("fact_budget", "date_id",          "dim_date",         "date_id"),
    ("fact_budget", "project_id",       "dim_project",      "project_id"),
    ("fact_budget", "cost_center_id",   "dim_cost_center",  "cost_center_id"),
    ("fact_budget", "profit_center_id", "dim_profit_center","profit_center_id"),
    ("fact_budget", "currency_id",      "dim_currency",     "currency_id"),

    # fact_forecast
    ("fact_forecast", "date_id",             "dim_date",             "date_id"),
    ("fact_forecast", "project_id",          "dim_project",          "project_id"),
    ("fact_forecast", "forecast_version_id", "dim_forecast_version", "forecast_version_id"),
    ("fact_forecast", "cost_center_id",      "dim_cost_center",      "cost_center_id"),
    ("fact_forecast", "scenario_id",         "dim_scenario",         "scenario_id"),
    ("fact_forecast", "currency_id",         "dim_currency",         "currency_id"),

    # fact_invoice
    ("fact_invoice", "date_id",          "dim_date",           "date_id"),
    ("fact_invoice", "client_id",        "dim_client",         "client_id"),
    ("fact_invoice", "engagement_id",    "dim_engagement",     "engagement_id"),
    ("fact_invoice", "invoice_id",       "dim_invoice",        "invoice_id"),
    ("fact_invoice", "contract_id",      "dim_contract",       "contract_id"),
    ("fact_invoice", "payment_method_id","dim_payment_method", "payment_method_id"),
    ("fact_invoice", "currency_id",      "dim_currency",       "currency_id"),

    # fact_payment
    ("fact_payment", "date_id",           "dim_date",           "date_id"),
    ("fact_payment", "client_id",         "dim_client",         "client_id"),
    ("fact_payment", "invoice_id",        "dim_invoice",        "invoice_id"),
    ("fact_payment", "payment_method_id", "dim_payment_method", "payment_method_id"),
    ("fact_payment", "currency_id",       "dim_currency",       "currency_id"),
    ("fact_payment", "legal_entity_id",   "dim_legal_entity",   "legal_entity_id"),
    ("fact_payment", "tax_type_id",       "dim_tax_type",       "tax_type_id"),

    # fact_contract
    ("fact_contract", "date_id",        "dim_date",         "date_id"),
    ("fact_contract", "client_id",      "dim_client",       "client_id"),
    ("fact_contract", "contract_id",    "dim_contract",     "contract_id"),
    ("fact_contract", "legal_entity_id","dim_legal_entity", "legal_entity_id"),
    ("fact_contract", "service_line_id","dim_service_line", "service_line_id"),
    ("fact_contract", "partner_id",     "dim_partner",      "partner_id"),
    ("fact_contract", "currency_id",    "dim_currency",     "currency_id"),

    # fact_sales_pipeline
    ("fact_sales_pipeline", "date_id",       "dim_date",        "date_id"),
    ("fact_sales_pipeline", "client_id",     "dim_client",      "client_id"),
    ("fact_sales_pipeline", "lead_source_id","dim_lead_source", "lead_source_id"),
    ("fact_sales_pipeline", "channel_id",    "dim_channel",     "channel_id"),
    ("fact_sales_pipeline", "market_id",     "dim_market",      "market_id"),

    # fact_client_interaction
    ("fact_client_interaction", "date_id",          "dim_date",         "date_id"),
    ("fact_client_interaction", "client_id",        "dim_client",       "client_id"),
    ("fact_client_interaction", "client_contact_id","dim_client_contact","client_contact_id"),
    ("fact_client_interaction", "meeting_type_id",  "dim_meeting_type", "meeting_type_id"),
    ("fact_client_interaction", "employee_id",      "dim_employee",     "employee_id"),
    ("fact_client_interaction", "channel_id",       "dim_channel",      "channel_id"),

    # fact_utilization
    ("fact_utilization", "date_id",           "dim_date",            "date_id"),
    ("fact_utilization", "employee_id",       "dim_employee",        "employee_id"),
    ("fact_utilization", "utilization_band_id","dim_utilization_band","utilization_band_id"),
    ("fact_utilization", "service_line_id",   "dim_service_line",    "service_line_id"),
    ("fact_utilization", "office_id",         "dim_location",        "location_id"),

    # fact_training
    ("fact_training", "date_id",     "dim_date",     "date_id"),
    ("fact_training", "employee_id", "dim_employee", "employee_id"),
    ("fact_training", "training_id", "dim_training", "training_id"),
    ("fact_training", "skill_id",    "dim_skill",    "skill_id"),
    ("fact_training", "job_role_id", "dim_job_role", "job_role_id"),

    # fact_recruitment
    ("fact_recruitment", "date_id",              "dim_date",              "date_id"),
    ("fact_recruitment", "job_role_id",          "dim_job_role",          "job_role_id"),
    ("fact_recruitment", "recruitment_stage_id", "dim_recruitment_stage", "recruitment_stage_id"),
    ("fact_recruitment", "office_id",            "dim_location",          "location_id"),
    ("fact_recruitment", "service_line_id",      "dim_service_line",      "service_line_id"),

    # fact_risk_assessment
    ("fact_risk_assessment", "date_id",           "dim_date",            "date_id"),
    ("fact_risk_assessment", "client_id",         "dim_client",          "client_id"),
    ("fact_risk_assessment", "process_id",        "dim_process",         "process_id"),
    ("fact_risk_assessment", "system_id",         "dim_system",          "system_id"),
    ("fact_risk_assessment", "compliance_rule_id","dim_compliance_rule", "compliance_rule_id"),

    # fact_audit_testing
    ("fact_audit_testing", "date_id",      "dim_date",     "date_id"),
    ("fact_audit_testing", "client_id",    "dim_client",   "client_id"),
    ("fact_audit_testing", "engagement_id","dim_engagement","engagement_id"),
    ("fact_audit_testing", "control_id",   "dim_control",  "control_id"),
    ("fact_audit_testing", "process_id",   "dim_process",  "process_id"),
    ("fact_audit_testing", "finding_id",   "dim_finding",  "finding_id"),

    # fact_data_quality
    ("fact_data_quality", "date_id",      "dim_date",            "date_id"),
    ("fact_data_quality", "data_domain_id","dim_data_domain",    "data_domain_id"),
    ("fact_data_quality", "dq_rule_id",   "dim_data_quality_rule","dq_rule_id"),
    ("fact_data_quality", "system_id",    "dim_system",          "system_id"),
    ("fact_data_quality", "dashboard_id", "dim_dashboard",       "dashboard_id"),

    # fact_issue_management
    ("fact_issue_management", "date_id",       "dim_date",       "date_id"),
    ("fact_issue_management", "client_id",     "dim_client",     "client_id"),
    ("fact_issue_management", "engagement_id", "dim_engagement", "engagement_id"),
    ("fact_issue_management", "finding_id",    "dim_finding",    "finding_id"),
    ("fact_issue_management", "remediation_id","dim_remediation","remediation_id"),
    ("fact_issue_management", "priority_id",   "dim_priority",   "priority_id"),

    # fact_sla_performance
    ("fact_sla_performance", "date_id",           "dim_date",          "date_id"),
    ("fact_sla_performance", "ticket_id",         "dim_ticket",        "ticket_id"),
    ("fact_sla_performance", "incident_id",       "dim_incident",      "incident_id"),
    ("fact_sla_performance", "change_request_id", "dim_change_request","change_request_id"),
    ("fact_sla_performance", "sla_id",            "dim_sla",           "sla_id"),
    ("fact_sla_performance", "priority_id",       "dim_priority",      "priority_id"),
    ("fact_sla_performance", "system_id",         "dim_system",        "system_id"),

    # fact_security_event
    ("fact_security_event", "date_id",          "dim_date",           "date_id"),
    ("fact_security_event", "system_id",        "dim_system",         "system_id"),
    ("fact_security_event", "security_event_id","dim_security_event", "security_event_id"),
    ("fact_security_event", "user_role_id",     "dim_user_role",      "user_role_id"),
    ("fact_security_event", "incident_id",      "dim_incident",       "incident_id"),

    # Reference bridge joins for dim_country
    ("dim_client", "country", "dim_country", "country_name"),
    ("dim_location", "country", "dim_country", "country_name"),
]

# ---------------------------------------------------------------------------
# ENTITY VALUE COLUMNS TO SEED FOR RAG ENTITY RESOLUTION
# Format: (table_name, column_name, synonyms_list_or_None)
# ---------------------------------------------------------------------------
ENTITY_VALUE_COLUMNS = [
    ("dim_client",       "industry",          ["sector", "vertical", "client industry"]),
    ("dim_client",       "region",            ["geography", "area", "client region"]),
    ("dim_client",       "risk_rating",       ["risk level", "client risk"]),
    ("dim_client",       "country",           ["nation", "client country"]),
    ("dim_engagement",   "service_line",      ["practice", "service area"]),
    ("dim_engagement",   "engagement_status", ["engagement state", "status"]),
    ("dim_engagement",   "engagement_type",   ["type of engagement"]),
    ("dim_project",      "project_status",    ["project state"]),
    ("dim_project",      "priority",          ["project priority"]),
    ("dim_employee",     "grade",             ["employee grade", "level"]),
    ("dim_employee",     "department",        ["team", "division"]),
    ("dim_employee",     "office_location",   ["office", "city", "location"]),
    ("dim_employee",     "employment_type",   ["employment category"]),
    ("dim_service_line", "service_line_name", ["service", "practice area"]),
    ("dim_industry",     "industry_name",     ["industry sector"]),
    ("dim_industry",     "sector",            ["business sector"]),
    ("dim_location",     "region",            ["office region", "area"]),
    ("dim_location",     "country",           ["office country"]),
    ("dim_priority",     "priority_name",     ["priority level", "urgency"]),
    ("dim_delivery_phase","phase_name",       ["project phase", "delivery stage"]),
    ("dim_incident",     "incident_severity", ["severity", "incident level"]),
    ("dim_ticket",       "ticket_priority",   ["ticket urgency"]),
    ("dim_ticket",       "ticket_status",     ["ticket state"]),
    ("dim_system",       "system_type",       ["system category"]),
    ("dim_system",       "criticality",       ["system criticality"]),
    ("dim_finding",      "finding_rating",    ["finding severity", "audit rating"]),
    ("dim_control",      "control_type",      ["control category"]),
    ("dim_training",     "training_category", ["training type"]),
    ("dim_skill",        "skill_category",    ["skill area"]),
    ("dim_job_role",     "job_family",        ["job category", "role family"]),
    ("dim_expense_type", "expense_category",  ["expense class"]),
    ("dim_travel_type",  "travel_class",      ["travel tier"]),
    ("dim_market",       "market_region",     ["market area"]),
    ("dim_market",       "market_maturity",   ["market stage"]),
    ("dim_channel",      "channel_type",      ["channel category"]),
    ("dim_lead_source",  "source_type",       ["lead type"]),
    ("dim_currency",     "currency_code",     ["currency", "FX"]),
    ("dim_country",      "country_name",      ["nation", "country"]),
    ("dim_country",      "continent",         ["region", "continent"]),
    ("dim_compliance_rule","compliance_domain",["compliance area", "regulation domain"]),
    ("dim_data_domain",  "sensitivity_level", ["data sensitivity", "classification"]),
    ("dim_security_event","event_severity",   ["security severity", "threat level"]),
    ("dim_sla",          "sla_category",      ["SLA type", "service level category"]),
    ("dim_forecast_version","forecast_cycle", ["forecast period"]),
    ("dim_scenario",     "scenario_type",     ["scenario category"]),
]
