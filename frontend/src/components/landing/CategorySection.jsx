import { CakeSlice, Coffee, CookingPot, Pizza, Sandwich, Soup, Utensils } from "lucide-react";

const categories = [
  { name: "Pizza", icon: Pizza, color: "category-coral" },
  { name: "Burgers", icon: Sandwich, color: "category-yellow" },
  { name: "Biryani", icon: CookingPot, color: "category-orange" },
  { name: "South Indian", icon: Soup, color: "category-green" },
  { name: "North Indian", icon: Utensils, color: "category-red" },
  { name: "Chinese", icon: CookingPot, color: "category-blue" },
  { name: "Cafe", icon: Coffee, color: "category-yellow" },
  { name: "Desserts", icon: CakeSlice, color: "category-pink" },
  { name: "Bakery", icon: CakeSlice, color: "category-coral" },
  { name: "Beverages", icon: Coffee, color: "category-blue" },
];

export default function CategorySection() {
  return (
    <section aria-labelledby="categories-heading" className="category-section section-pad">
      <div className="category-heading">
        <div>
          <p className="eyebrow">A little food for thought</p>
          <h2 id="categories-heading">What sounds good today?</h2>
        </div>
        <p>Explore restaurant menus for current dishes and availability.</p>
      </div>
      <ul className="category-list">
        {categories.map(({ name, icon: Icon, color }) => (
          <li className={`category-item ${color}`} key={name}>
            <span aria-hidden="true" className="category-icon"><Icon size={25} strokeWidth={1.7} /></span>
            <span>{name}</span>
          </li>
        ))}
      </ul>
      <p className="category-note">Categories are inspiration only; the live restaurant list does not currently filter by cuisine.</p>
    </section>
  );
}
