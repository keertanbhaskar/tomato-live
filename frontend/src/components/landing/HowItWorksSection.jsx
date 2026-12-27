import { ArrowRight, Search, ShoppingBag, Bike } from "lucide-react";
import { Link } from "react-router-dom";

const steps = [
  {
    number: "01",
    title: "Discover",
    description: "Find local restaurants and explore their menus.",
    icon: Search,
  },
  {
    number: "02",
    title: "Order",
    description: "Choose what you love and place your order.",
    icon: ShoppingBag,
  },
  {
    number: "03",
    title: "Track Live",
    description: "Follow clear updates as your order makes its way to you.",
    icon: Bike,
  },
];

export default function HowItWorksSection() {
  return (
    <section aria-labelledby="how-it-works-heading" className="how-section section-pad" id="how-it-works">
      <div className="section-heading-centered">
        <p className="eyebrow">Good food, made simple</p>
        <h2 id="how-it-works-heading">Three steps to a better meal</h2>
        <p>From first craving to final bite, Tomato Live keeps things easy to follow.</p>
      </div>
      <ol className="steps-grid">
        {steps.map(({ number, title, description, icon: Icon }, index) => (
          <li className="step-card" key={number}>
            <div className="step-topline">
              <span className="step-number">{number}</span>
              {index < steps.length - 1 ? <span aria-hidden="true" className="step-connector" /> : null}
            </div>
            <span aria-hidden="true" className="step-icon"><Icon size={24} strokeWidth={1.8} /></span>
            <h3>{title}</h3>
            <p>{description}</p>
          </li>
        ))}
      </ol>
      <Link className="text-link how-link" to="/#restaurants">
        Start exploring <ArrowRight aria-hidden="true" size={17} />
      </Link>
    </section>
  );
}
