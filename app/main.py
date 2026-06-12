import logging
import uuid
import time
from fastapi import FastAPI,HTTPException, Request,status
from fastapi.middleware.cors import CORSMiddleware
from colorama import Fore, Style, init
from .core.config import settings


# Initialize colorama for cross-platform colors
init(autoreset=True)

# Configure the logger
logger = logging.getLogger("api_observability")
logger.setLevel(logging.INFO)

# Create a custom formatter
class PrettyFormatter(logging.Formatter):
    def format(self, record):
        color = Fore.CYAN
        if record.levelno >= logging.ERROR: color = Fore.RED
        elif record.levelno >= logging.WARNING: color = Fore.YELLOW
        
        # Create a visual separator
        separator = f"{Fore.WHITE}{'─' * 50}"
        log_msg = super().format(record)
        return f"\n{separator}\n{color}LOG: {Style.BRIGHT}{log_msg}\n{separator}"

handler = logging.StreamHandler()
handler.setFormatter(PrettyFormatter('%(asctime)s | %(levelname)s | %(message)s'))
logger.addHandler(handler)


app: FastAPI = FastAPI(title=settings.APP_NAME,version=settings.APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())[:8]  # Shortened for readability
    start_time = time.perf_counter()

    try:
        response = await call_next(request)
        latency = (time.perf_counter() - start_time) * 1000
        
        # Color-coded status
        status_color = Fore.GREEN if response.status_code < 400 else Fore.RED
        
        log_payload = (
            f"ID: {Fore.YELLOW}{request_id}{Style.RESET_ALL} | "
            f"METHOD: {Fore.MAGENTA}{request.method}{Style.RESET_ALL} | "
            f"PATH: {request.url.path} | "
            f"STATUS: {status_color}{response.status_code}{Style.RESET_ALL} | "
            f"LATENCY: {Fore.GREEN}{latency:.2f}ms"
        )
        
        logger.info(log_payload)
        
        response.headers['X-Request-ID'] = request_id
        response.headers['X-Process-Time'] = f"{latency:.2f}ms"
        return response

    except Exception as e:
        logger.error(f"ID: {request_id} | CRITICAL ERROR: {str(e)}")
        raise

from app.routers import api_router
app.include_router(api_router,prefix="/api")


@app.get("/",tags=["root"])
async def root():
    return {
        "message": "Welcome to Crypto to Fiat converter",
        "status": status.HTTP_200_OK
    }