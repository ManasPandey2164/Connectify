from typing import Any, Dict, Literal, Optional, Union
from pydantic import BaseModel, Field


class BaseSignalMessage(BaseModel):
    type: str
    userId: Optional[str] = None


class OfferSignal(BaseSignalMessage):
    type: Literal["offer"] = "offer"
    offer: Dict[str, Any]
    userId: str
    name: Optional[str] = None


class AnswerSignal(BaseSignalMessage):
    type: Literal["answer"] = "answer"
    answer: Dict[str, Any]
    userId: str


class IceCandidateSignal(BaseSignalMessage):
    type: Literal["ICEcandidate"] = "ICEcandidate"
    candidate: Dict[str, Any]
    userId: str


class CallRejectedSignal(BaseSignalMessage):
    type: Literal["call-rejected"] = "call-rejected"
    userId: Optional[str] = None
    message: Optional[str] = None


class CallEndedSignal(BaseSignalMessage):
    type: Literal["call-ended"] = "call-ended"
    userId: Optional[str] = None


SignalMessage = Union[
    OfferSignal,
    AnswerSignal,
    IceCandidateSignal,
    CallRejectedSignal,
    CallEndedSignal,
]
