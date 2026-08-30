from pydantic import BaseModel

class GenerateRequest(BaseModel):
    prompt: str


class CheckoutRequest(BaseModel):
    plan_name: str