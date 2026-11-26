from pydantic import BaseModel
from typing import Optional, Literal

class SignalingMessage(BaseModel):
    type: Literal["offer","answer","candidate"]
    sdp: Optional[str] = None
    sdpType: Optional[str] = None
    candidate: Optional[str] = None
    sdpMid: Optional[str] = None
    sdpLineIndex: Optional[int] = None