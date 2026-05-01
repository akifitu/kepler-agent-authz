/// Action'ın risk seviyesi. Catalog ile senkron tutulmalı.
enum RiskTier {
  low,
  medium,
  high;

  static RiskTier fromString(String value) {
    switch (value.toLowerCase()) {
      case 'low':
        return RiskTier.low;
      case 'medium':
      case 'med':
        return RiskTier.medium;
      case 'high':
        return RiskTier.high;
      default:
        return RiskTier.medium;
    }
  }

  String get wireValue => name;
}
