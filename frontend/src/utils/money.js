export function formatPaise(pricePaise) {
  if (!Number.isSafeInteger(pricePaise) || pricePaise < 0) {
    throw new TypeError("Price must be a non-negative integer number of paise.");
  }

  const amount = BigInt(pricePaise);
  const rupees = new Intl.NumberFormat("en-IN").format(amount / 100n);
  const paise = (amount % 100n).toString().padStart(2, "0");
  return `₹${rupees}.${paise}`;
}
