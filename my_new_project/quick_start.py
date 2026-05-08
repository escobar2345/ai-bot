#!/usr/bin/env python3
"""
⚡ QUICK START: Strategy Generation + Backtesting Integration

This script demonstrates the complete workflow between cryptobq.py and cryptobacktest.py

USAGE:
    python quick_start.py
    - Follow the prompts
    - Generate a strategy
    - Automatically backtest it
    - See results instantly
"""

import os
import sys
from pathlib import Path

def check_dependencies():
    """Verify all required packages are installed"""
    print("✅ Checking dependencies...")
    
    required_packages = {
        'pandas': 'Data processing',
        'numpy': 'Numerical computing',
        'matplotlib': 'Plotting',
    }
    
    missing = []
    for package, description in required_packages.items():
        try:
            __import__(package)
            print(f"  ✓ {package:<15} {description}")
        except ImportError:
            print(f"  ✗ {package:<15} {description} - MISSING")
            missing.append(package)
    
    if missing:
        print(f"\n⚠️  Missing packages: {', '.join(missing)}")
        print(f"\nInstall with:")
        print(f"  pip install {' '.join(missing)}")
        return False
    
    print("\n✅ All dependencies OK!\n")
    return True


def check_api_keys():
    """Check for required API keys"""
    print("🔑 Checking API keys...")
    
    keys_needed = {
        'ANTHROPIC_API_KEY': 'Claude AI (for strategy generation)',
    }
    
    keys_found = 0
    for key, description in keys_needed.items():
        if os.getenv(key):
            print(f"  ✓ {key:<25} {description}")
            keys_found += 1
        else:
            print(f"  ⚠️  {key:<25} {description} - NOT SET")
    
    if keys_found < len(keys_needed):
        print(f"\n💡 To enable strategy generation:")
        print(f"   Set ANTHROPIC_API_KEY environment variable")
        print(f"   Get it from: https://console.anthropic.com/")
    
    print()
    return keys_found > 0


def show_menu():
    """Display main menu"""
    print("="*70)
    print("  🚀 STRATEGY GENERATION + BACKTESTING INTEGRATION")
    print("="*70)
    print("\n  What would you like to do?\n")
    print("  1. 🤖 Generate new strategy + Backtest")
    print("  2. 📊 Backtest existing strategy")
    print("  3. 📖 View integration guide")
    print("  4. ⚙️  Run basic health check")
    print("  5. ❌ Exit")
    print()
    
    choice = input("  Enter your choice (1-5): ").strip()
    return choice


def run_integration():
    """Launch the main integration script"""
    print("\n" + "="*70)
    print("  🚀 Starting Strategy Integration Tool")
    print("="*70)
    print("\nLaunching: python strategy_integration.py\n")
    
    try:
        os.system("python strategy_integration.py")
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted")
        return


def quick_health_check():
    """Quick validation that everything works"""
    print("\n" + "="*70)
    print("  ⚙️  QUICK HEALTH CHECK")
    print("="*70 + "\n")
    
    checks = {
        'Dependencies': check_dependencies,
        'API Keys': check_api_keys,
    }
    
    all_ok = True
    for name, check_func in checks.items():
        try:
            if not check_func():
                all_ok = False
        except Exception as e:
            print(f"  ✗ {name} check failed: {e}\n")
            all_ok = False
    
    print("="*70)
    if all_ok:
        print("  ✅ READY TO GO!")
        print("  Run: python strategy_integration.py")
    else:
        print("  ⚠️  SOME ISSUES FOUND")
        print("  Fix the issues above, then try again")
    print("="*70 + "\n")


def show_guide():
    """Show the integration guide"""
    guide_path = Path("STRATEGY_INTEGRATION_GUIDE.md")
    
    if not guide_path.exists():
        print("❌ STRATEGY_INTEGRATION_GUIDE.md not found")
        return
    
    print("\n" + "="*70)
    print("  📖 INTEGRATION GUIDE")
    print("="*70 + "\n")
    
    with open(guide_path, 'r') as f:
        print(f.read())


def main():
    """Main entry point"""
    print("\n")
    
    while True:
        choice = show_menu()
        
        if choice == '1':
            run_integration()
        
        elif choice == '2':
            print("\n  Launching backtester for existing strategy...")
            print("  Running: python strategy_integration.py\n")
            os.system("python strategy_integration.py")
        
        elif choice == '3':
            show_guide()
        
        elif choice == '4':
            quick_health_check()
        
        elif choice == '5':
            print("\n  👋 Goodbye!\n")
            sys.exit(0)
        
        else:
            print("  ❌ Invalid choice. Please try again.\n")
        
        input("\n  Press Enter to continue...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  👋 Goodbye!\n")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)
