from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()


def get_env_var(name: str, required: bool = True, default=None, var_type=str):
    """
    Get and validate environment variable with type conversion.
    
    Args:
        name: Environment variable name
        required: Whether the variable is required
        default: Default value if not set
        var_type: Type to convert to (str, int, float, bool)
    
    Returns:
        Converted environment variable value
        
    Raises:
        ValueError: If required variable is missing or type conversion fails
    """
    value = os.getenv(name)
    
    if value is None:
        if required and default is None:
            raise ValueError(
                f"`{name}` must be set in .env file/environment variables"
            )
        return default
    
    # Type conversion
    try:
        if var_type == int:
            return int(value)
        elif var_type == float:
            return float(value)
        elif var_type == bool:
            return value.lower() in ('true', '1', 'yes', 'on')
        else:
            return value
    except ValueError as e:
        raise ValueError(f"`{name}` must be a valid {var_type.__name__}: {e}")


# HTTP Server Configuration
HTTP_PORT = get_env_var("HTTP_PORT", var_type=int)

# Gemini AI Configuration
GEMINI_MODEL = get_env_var("GEMINI_MODEL")
GEMINI_API_KEY = get_env_var("GEMINI_API_KEY")

# Embedding Configuration
EMBEDDING_MODEL = get_env_var("EMBEDDING_MODEL")

# RAG Configuration
RAG_TOP_K = get_env_var("RAG_TOP_K", var_type=int, default=5)

# Optional Configuration
DEBUG = get_env_var("DEBUG", required=False, default=False, var_type=bool)

# Validation
if HTTP_PORT < 1 or HTTP_PORT > 65535:
    raise ValueError(f"HTTP_PORT must be between 1 and 65535, got {HTTP_PORT}")

if RAG_TOP_K < 1 or RAG_TOP_K > 100:
    raise ValueError(f"RAG_TOP_K must be between 1 and 100, got {RAG_TOP_K}")

if not GEMINI_API_KEY or len(GEMINI_API_KEY) < 10:
    raise ValueError("GEMINI_API_KEY appears to be invalid or too short")
