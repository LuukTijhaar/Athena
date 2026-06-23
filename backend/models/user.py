from pydantic import BaseModel


class User(BaseModel):
    email: str
    name: str
    oid: str  # Azure AD object ID
    tenant_id: str  # Azure AD tenant ID or configured fallback tenant
