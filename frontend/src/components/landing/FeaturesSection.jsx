import { BellRing, Compass, CreditCard, MapPin, PackageCheck, Search } from "lucide-react";

const features = [
  {
    icon: MapPin,
    title: "Real-time tracking",
    description: "Follow delivery updates as they are shared for your order.",
  },
  {
    icon: Compass,
    title: "Local discovery",
    description: "Explore restaurants listed in the Tomato Live service.",
  },
  {
    icon: Search,
    title: "Easy to explore",
    description: "Find a restaurant by name and open its current menu.",
  },
  {
    icon: PackageCheck,
    title: "Clear order status",
    description: "See meaningful progress from order placement to delivery.",
  },
  {
    icon: CreditCard,
    title: "Payment visibility",
    description: "Check the payment status associated with your order.",
  },
  {
    icon: BellRing,
    title: "Helpful updates",
    description: "Stay in the loop when your delivery status changes.",
  },
];

export default function FeaturesSection() {
  return (
    <section aria-labelledby="features-heading" className="features-section section-pad" id="why-tomato">
      <div className="section-heading-row features-heading-row">
        <div>
          <p className="eyebrow">The Tomato Live difference</p>
          <h2 id="features-heading">More than a meal on the move</h2>
        </div>
        <p className="section-intro">Thoughtful details make every order easier to understand.</p>
      </div>
      <div className="features-grid">
        {features.map(({ icon: Icon, title, description }) => (
          <article className="feature-card" key={title}>
            <span className="feature-icon"><Icon aria-hidden="true" size={21} strokeWidth={1.8} /></span>
            <h3>{title}</h3>
            <p>{description}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
