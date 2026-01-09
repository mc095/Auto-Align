"""LLM service for handling different LLM providers."""
from typing import Optional
import ollama
from openai import OpenAI
from config import settings
import requests
import asyncio
try:
    import google.generativeai as genai
except ImportError:
    genai = None
try:
    from groq import Groq
except ImportError:
    Groq = None


class LLMService:
    """Service for interacting with LLM providers."""
    _instance = None
    _initialized = False
    
    def __new__(cls):
        """Singleton pattern to avoid multiple initializations."""
        if cls._instance is None:
            cls._instance = super(LLMService, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        # Only initialize once
        if self._initialized:
            return
        
        self.provider = settings.llm_provider
        
        # Initialize OpenAI client for OpenAI or OpenRouter
        if self.provider == "openai" and settings.openai_api_key:
            self.openai_client = OpenAI(api_key=settings.openai_api_key)
        elif self.provider == "openrouter":
            # For OpenRouter, we'll use direct requests for better control
            if not settings.openrouter_api_key:
                import logging
                logger = logging.getLogger(__name__)
                logger.warning("OpenRouter provider selected but API key not found in .env file")
            
            self.openrouter_api_key = settings.openrouter_api_key or ""
            self.openrouter_base_url = settings.openrouter_base_url.rstrip('/')
            if self.openrouter_base_url.endswith('/chat/completions'):
                self.openrouter_base_url = self.openrouter_base_url[:-16]
            
            # Ensure base URL is correct
            if not self.openrouter_base_url:
                self.openrouter_base_url = "https://openrouter.ai/api/v1"
            
            self.openai_client = None  # We'll use requests for OpenRouter
        elif self.provider == "gemini":
            # Initialize Gemini
            if not genai:
                raise ImportError("google-generativeai package not installed. Run: pip install google-generativeai")
            
            if not settings.gemini_api_key:
                import logging
                logger = logging.getLogger(__name__)
                logger.warning("Gemini provider selected but API key not found in .env file")
            
            genai.configure(api_key=settings.gemini_api_key or "")
            self.gemini_api_key = settings.gemini_api_key or ""
            self.gemini_model_name = settings.gemini_model
            self.openai_client = None
        elif self.provider == "groq":
            # Initialize Groq for fast inference
            if not Groq:
                raise ImportError("groq package not installed. Run: pip install groq")
            
            groq_api_key = settings.groq_api_key or ""
            if not groq_api_key or groq_api_key.strip() == "":
                import logging
                logger = logging.getLogger(__name__)
                logger.error("Groq provider selected but API key is empty or not found in .env file")
                logger.error(f"Please set GROQ_API_KEY in your .env file")
                raise ValueError("Groq API key not configured. Please set GROQ_API_KEY in .env file")
            
            # Strip whitespace from API key
            groq_api_key = groq_api_key.strip()
            
            # Debug: Check API key format
            import logging
            logger = logging.getLogger(__name__)
            
            # Groq API keys should start with 'gsk_' and be 50+ characters
            if not groq_api_key.startswith('gsk_'):
                logger.warning(f"Groq API key doesn't start with 'gsk_'. This might be invalid.")
            
            if len(groq_api_key) < 50:
                logger.warning(f"Groq API key seems short (length: {len(groq_api_key)}). Valid keys are typically 50+ characters.")
                logger.warning(f"Please verify your API key at: https://console.groq.com/")
            
            logger.info(f"Initializing Groq client with model: {settings.groq_model}")
            logger.info(f"API key length: {len(groq_api_key)} characters")
            logger.info(f"API key starts with: {groq_api_key[:7]}..." if len(groq_api_key) > 7 else "API key too short")
            
            try:
                # Store API key for debugging
                self._groq_api_key = groq_api_key
                
                # Try initializing with explicit API key
                self.groq_client = Groq(api_key=groq_api_key)
                self.groq_model = settings.groq_model
                logger.info(f"Groq client initialized successfully")
                
                # Test the client with a simple request to verify API key
                try:
                    test_response = self.groq_client.chat.completions.create(
                        model=self.groq_model,
                        messages=[{"role": "user", "content": "test"}],
                        max_completion_tokens=5
                    )
                    logger.info("✅ Groq API key verified - test request successful")
                except Exception as test_error:
                    logger.warning(f"⚠️  Groq API key test failed: {test_error}")
                    logger.warning("The key might be invalid. Please check https://console.groq.com/")
            except Exception as e:
                logger.error(f"Failed to initialize Groq client: {e}")
                raise
            self.openai_client = None
        else:
            self.openai_client = None
        
        # Mark as initialized
        LLMService._initialized = True
    
    async def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate a response from the LLM."""
        if self.provider == "ollama":
            return await self._generate_ollama(prompt, system_prompt)
        elif self.provider == "openai":
            return await self._generate_openai(prompt, system_prompt)
        elif self.provider == "openrouter":
            return await self._generate_openrouter(prompt, system_prompt)
        elif self.provider == "gemini":
            return await self._generate_gemini(prompt, system_prompt)
        elif self.provider == "groq":
            return await self._generate_groq(prompt, system_prompt)
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")
    
    async def _generate_ollama(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate using Ollama."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        # Run in executor to make it non-blocking
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: ollama.chat(
                model=settings.ollama_model,
                messages=messages
            )
        )
        return response['message']['content']
    
    async def _generate_openai(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate using OpenAI."""
        if not self.openai_client:
            raise ValueError("OpenAI API key not configured")
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = self.openai_client.chat.completions.create(
            model=settings.openai_model,
            messages=messages
        )
        return response.choices[0].message.content
    
    async def _generate_openrouter(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate using OpenRouter with direct API calls."""
        if not self.openrouter_api_key:
            raise ValueError("OpenRouter API key not configured")
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        # Construct the full URL - ensure it's correct
        base_url = self.openrouter_base_url.rstrip('/')
        url = f"{base_url}/chat/completions"
        
        # Debug logging
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"OpenRouter request - URL: {url}, Model: {settings.openrouter_model}")
        
        headers = {
            "Authorization": f"Bearer {self.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com",
            "X-Title": "Dialectical Hallucination Detector"
        }
        
        payload = {
            "model": settings.openrouter_model,
            "messages": messages
        }
        
        # Enable reasoning for gpt-oss models
        if "gpt-oss" in settings.openrouter_model.lower():
            payload["reasoning"] = {"enabled": True}
        
        # Make the request in executor to avoid blocking
        loop = asyncio.get_event_loop()
        
        def make_request():
            try:
                resp = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=60
                )
                return resp
            except requests.exceptions.RequestException as e:
                # Log the error details
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"OpenRouter request failed: {e}")
                logger.error(f"URL: {url}")
                logger.error(f"Headers: {dict(headers)}")
                logger.error(f"Payload: {payload}")
                raise
        
        response = await loop.run_in_executor(None, make_request)
        
        # Check response status
        if response.status_code == 404:
            error_msg = response.text
            try:
                error_data = response.json()
                error_msg = error_data.get('error', {}).get('message', error_msg)
            except:
                pass
            
            # Provide helpful error message
            if "data policy" in error_msg.lower() or "privacy" in error_msg.lower():
                raise ValueError(
                    f"OpenRouter privacy settings not configured. "
                    f"Please visit https://openrouter.ai/settings/privacy and enable free model publication. "
                    f"Error: {error_msg}"
                )
            else:
                raise ValueError(
                    f"OpenRouter API returned 404. "
                    f"URL: {url}, "
                    f"Model: {settings.openrouter_model}, "
                    f"Error: {error_msg}. "
                    f"Please check your API key and model name."
                )
        
        response.raise_for_status()
        result = response.json()
        
        # Handle response with or without reasoning
        message = result['choices'][0]['message']
        content = message.get('content', '')
        
        if not content and 'reasoning_details' in message:
            # If content is empty but reasoning exists, extract from reasoning
            reasoning = message.get('reasoning_details', [])
            if reasoning and len(reasoning) > 0:
                content = reasoning[-1].get('content', '')
        
        return content
    
    async def _generate_gemini(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate using Google Gemini."""
        if not self.gemini_api_key:
            raise ValueError("Gemini API key not configured")
        
        # Create model instance
        model = genai.GenerativeModel(self.gemini_model_name)
        
        # Combine system prompt and user prompt
        full_prompt = prompt
        if system_prompt:
            full_prompt = f"{system_prompt}\n\n{prompt}"
        
        # Run in executor to make it non-blocking
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: model.generate_content(full_prompt)
        )
        
        return response.text
    
    async def _generate_groq(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate using Groq for fast inference."""
        if not self.groq_client:
            raise ValueError("Groq client not initialized. Check your API key.")
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        # Run in executor to make it non-blocking
        loop = asyncio.get_event_loop()
        
        def make_request():
            try:
                completion = self.groq_client.chat.completions.create(
                    model=self.groq_model,
                    messages=messages,
                    temperature=1,
                    max_completion_tokens=1024,
                    top_p=1,
                    stream=False,
                    stop=None
                )
                return completion
            except Exception as e:
                import logging
                logger = logging.getLogger(__name__)
                error_str = str(e)
                logger.error(f"Groq API error: {error_str}")
                logger.error(f"Model: {self.groq_model}")
                logger.error(f"Messages count: {len(messages)}")
                
                # Check if it's an API key issue
                if "401" in error_str or "invalid_api_key" in error_str.lower() or "unauthorized" in error_str.lower():
                    logger.error("⚠️  API Key Issue Detected!")
                    logger.error("Please verify:")
                    logger.error("1. Your API key is correct at https://console.groq.com/")
                    logger.error("2. Your .env file has: GROQ_API_KEY=gsk_your_full_key_here")
                    logger.error("3. No quotes or spaces around the key")
                    logger.error("4. You've restarted the server after changing .env")
                    logger.error(f"5. Current API key length: {len(getattr(self, '_groq_api_key', 'unknown'))} chars")
                
                raise
        
        try:
            response = await loop.run_in_executor(None, make_request)
            return response.choices[0].message.content
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error in Groq generation: {e}")
            if "401" in str(e) or "invalid_api_key" in str(e).lower():
                raise ValueError(
                    f"Groq API key is invalid. Please check your GROQ_API_KEY in .env file. "
                    f"Get your API key from: https://console.groq.com/"
                )
            raise
