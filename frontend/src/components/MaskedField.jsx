import React, { useState } from 'react';

const MaskedField = ({ label, value, isMasked = true }) => {
  const [revealed, setRevealed] = useState(false);
  const displayValue = value || 'Not found';

  // If the value is "Not found" or similar, just show it
  if (displayValue === 'Not found' || displayValue === '') {
    return (
      <div>
        <span className="text-xs text-slate-400 block">{label}</span>
        <span className="text-slate-400 italic text-sm">{displayValue}</span>
      </div>
    );
  }

  // If not masked, just show the value
  if (!isMasked) {
    return (
      <div>
        <span className="text-xs text-slate-400 block">{label}</span>
        <span className="text-slate-700 font-medium">{displayValue}</span>
      </div>
    );
  }

  const getMaskedValue = () => {
    if (displayValue.includes('@')) {
      // Email masking
      const [local, domain] = displayValue.split('@');
      if (!local || local.length <= 2) return `***@${domain || '***'}`;
      return `${local[0]}***${local[local.length - 1]}@${domain || '***'}`;
    }
    
    if (displayValue.match(/\d/)) {
      const coded = String(displayValue).trim().match(/^(\+\d+)\s*(.*)$/);
      if (coded) {
        if (coded[2].includes('*')) return `${coded[1]} ${coded[2]}`.trim();
        const national = coded[2].replace(/\D/g, '');
        const tail = national.slice(-4);
        const hidden = '*'.repeat(Math.max(national.length - 4, 0));
        return `${coded[1]} ${hidden}${tail}`.trim();
      }
      const digits = displayValue.replace(/\D/g, '');
      if (digits.length <= 4) return '***-***-****';
      const last4 = digits.slice(-4);
      const masked = '*'.repeat(Math.min(digits.length - 4, 6)) + last4;
      return masked;
    }
    
    // Name masking (keep first and last character)
    if (displayValue.length > 2) {
      const parts = displayValue.split(' ');
      return parts.map(part => {
        if (part.length > 2) {
          return part[0] + '*'.repeat(part.length - 2) + part[part.length - 1];
        }
        return part;
      }).join(' ');
    }
    
    return displayValue;
  };

  const maskedValue = getMaskedValue();
  const showMasked = isMasked && !revealed;

  return (
    <div>
      <span className="text-xs text-slate-400 block">{label}</span>
      <div className="flex items-center gap-2">
        <span className={`font-medium ${showMasked ? 'text-slate-500' : 'text-slate-700'}`}>
          {showMasked ? maskedValue : displayValue}
        </span>
        {isMasked && displayValue !== 'Not found' && (
          <button 
            onClick={() => setRevealed(!revealed)}
            className="text-xs text-indigo-500 hover:text-indigo-700 transition"
          >
            {revealed ? 'Hide' : 'Reveal'}
          </button>
        )}
      </div>
    </div>
  );
};

export default MaskedField;