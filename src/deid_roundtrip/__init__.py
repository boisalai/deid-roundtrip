"""De-identify a document locally, then restore the real values in the answer."""

import os

# Everything runs on this machine: Pydantic AI must not look for its updates on the web.
os.environ["PYDANTIC_AI_NO_VERSION_CHECK"] = "1"
