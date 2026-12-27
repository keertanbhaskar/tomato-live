import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";

export default function FinalCTASection() {
  return (
    <section aria-labelledby="final-cta-heading" className="final-cta section-pad">
      <div className="final-cta-mark" aria-hidden="true">T</div>
      <p className="eyebrow eyebrow-light">Good food is calling</p>
      <h2 id="final-cta-heading">Ready to Discover Something Delicious?</h2>
      <p>Your next favourite meal is just a few clicks away.</p>
      <div className="final-cta-actions">
        <Link className="button button-light button-large" to="/#restaurants">
          Explore restaurants <ArrowRight aria-hidden="true" size={18} />
        </Link>
        <Link className="button button-dark-outline button-large" to="/register">
          Create account
        </Link>
      </div>
    </section>
  );
}
