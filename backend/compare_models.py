"""
Multi-Model Comparison Runner
Tests all available models and generates a comparison report.
"""

import asyncio
import json
from datetime import datetime
from test_runner import TestRunner, get_current_model, API_URL
import httpx


async def get_available_models():
    """Get list of available models from API."""
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(f"{API_URL}/api/models")
            data = resp.json()
            return data.get("models", [])
        except Exception as e:
            print(f"Error fetching models: {e}")
            return []


async def set_model(model_id: str):
    """Set the current model."""
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(f"{API_URL}/api/models/{model_id}")
            return resp.status_code == 200
        except Exception as e:
            print(f"Error setting model: {e}")
            return False


async def run_comparison():
    """Run tests on all available models and compare."""
    print("\n" + "="*70)
    print("MULTI-MODEL COMPARISON TEST")
    print("="*70)
    
    models = await get_available_models()
    if not models:
        print("No models available!")
        return
    
    print(f"\nFound {len(models)} models:")
    for m in models:
        print(f"  - {m['id']}: {m['name']}")
    
    all_results = []
    
    for model in models:
        model_id = model["id"]
        model_name = model["name"]
        
        print(f"\n{'='*70}")
        print(f"TESTING: {model_name}")
        print(f"{'='*70}")
        
        # Switch to this model
        if not await set_model(model_id):
            print(f"  ⚠️ Failed to switch to {model_id}, skipping...")
            continue
        
        # Wait for model switch and rate limit reset
        print(f"  Waiting for rate limit cooldown...")
        await asyncio.sleep(3)
        
        # Run tests
        runner = TestRunner()
        try:
            results = await runner.run_all_tests(model_name)
            all_results.append(results)
            
            # Wait between models to avoid rate limiting
            print(f"  Waiting before next model...")
            await asyncio.sleep(5)
        except Exception as e:
            print(f"  ❌ Error testing {model_id}: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    # Generate comparison report
    print("\n" + "="*70)
    print("COMPARISON RESULTS")
    print("="*70 + "\n")
    
    # Sort by pass rate
    all_results.sort(key=lambda x: x["summary"]["pass_rate"], reverse=True)
    
    print(f"{'Model':<40} {'Score':>10} {'Pass%':>8} {'Avg Time':>12}")
    print("-" * 70)
    
    for result in all_results:
        model = result["model"][:38]
        score = f"{result['summary']['total_passed']}/{result['summary']['total_tests']}"
        rate = f"{result['summary']['pass_rate']}%"
        time_ms = f"{result['summary']['avg_response_time_ms']:.0f}ms"
        
        # Rating emoji
        if result['summary']['pass_rate'] >= 90:
            emoji = "🏆"
        elif result['summary']['pass_rate'] >= 75:
            emoji = "✅"
        elif result['summary']['pass_rate'] >= 60:
            emoji = "⚠️"
        else:
            emoji = "❌"
        
        print(f"{emoji} {model:<38} {score:>10} {rate:>8} {time_ms:>12}")
    
    print("-" * 70)
    
    # Declare winner
    if all_results:
        winner = all_results[0]
        print(f"\n🏆 BEST MODEL: {winner['model']}")
        print(f"   Score: {winner['summary']['pass_rate']}%")
        print(f"   Avg Response Time: {winner['summary']['avg_response_time_ms']:.0f}ms")
    
    # Save comparison results
    comparison_data = {
        "timestamp": datetime.now().isoformat(),
        "models_tested": len(all_results),
        "results": all_results
    }
    
    filename = f"model_comparison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(comparison_data, f, indent=2)
    
    print(f"\n📊 Full comparison saved to: {filename}")
    print("="*70 + "\n")


if __name__ == "__main__":
    asyncio.run(run_comparison())
