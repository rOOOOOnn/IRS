"""Legacy alias for curve construction and pricing. Risk and backtesting run separately."""

if __package__:
    from .run_curve_pricing_pipeline import main
else:
    from run_curve_pricing_pipeline import main

if __name__ == "__main__":
    main()
