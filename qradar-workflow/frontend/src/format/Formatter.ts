/** English number and money formatting for the whole UI. */
export class Formatter {
  static number(value: number | null | undefined, decimals = 0): string {
    if (value === null || value === undefined) return "n/a";
    return value.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  }

  static euro(value: number): string {
    if (value > 0 && value < 0.01) return "€ <0.01";
    return `€ ${Formatter.number(value, 2)}`;
  }

  static seconds(value: number): string {
    return `${Formatter.number(value, 1)} s`;
  }

  static plural(count: number, singular: string, plural = `${singular}s`): string {
    return count === 1 ? singular : plural;
  }
}
