from pydantic import BaseModel


class User(BaseModel):
    email: str
    name: str
    oid: str  # Azure AD object ID
