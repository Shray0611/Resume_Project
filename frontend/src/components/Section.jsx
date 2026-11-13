import React from 'react';

const Section = ({ title, children }) => {
  return (
    <div className="border-b border-slate-200 pb-4 last:border-0">
      <h3 className="text-lg font-semibold text-slate-800 mb-3">{title}</h3>
      <div className="text-sm text-slate-700">
        {children}
      </div>
    </div>
  );
};

export default Section;