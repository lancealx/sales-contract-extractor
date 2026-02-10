import React from 'react';
import { Contract } from '../types/contract';

interface FieldEditorProps {
  contract: Contract;
  isEditing: boolean;
  onChange: (contract: Contract) => void;
  onFieldClick: (field: string, value: string) => void;
  selectedField: string | null;
}

const FieldEditor: React.FC<FieldEditorProps> = ({
  contract,
  isEditing,
  onChange,
  onFieldClick,
  selectedField
}) => {
  const handleChange = (path: string, value: any) => {
    const updated = { ...contract };
    const keys = path.split('.');
    let current: any = updated;
    
    for (let i = 0; i < keys.length - 1; i++) {
      current[keys[i]] = { ...current[keys[i]] };
      current = current[keys[i]];
    }
    current[keys[keys.length - 1]] = value;
    
    onChange(updated);
  };

  const FieldRow: React.FC<{ label: string; fieldKey: string; value?: string | number; isClickable?: boolean }> = ({
    label,
    fieldKey,
    value,
    isClickable = true
  }) => (
    <div
      className={`py-2 border-b ${
        selectedField === fieldKey ? 'bg-yellow-50 border-yellow-300' : ''
      } ${isClickable ? 'cursor-pointer hover:bg-gray-50' : ''}`}
      onClick={() => isClickable && value && onFieldClick(fieldKey, String(value))}
    >
      <label className="text-sm text-gray-500 block">{label}</label>
      {isEditing ? (
        <input
          type="text"
          value={value || ''}
          onChange={(e) => handleChange(fieldKey, e.target.value)}
          className="w-full border rounded px-2 py-1 mt-1"
        />
      ) : (
        <span className={`${value ? 'text-gray-900' : 'text-gray-400 italic'}`}>
          {value || 'Not found'}
        </span>
      )}
    </div>
  );

  return (
    <div className="space-y-6">
      {/* Parties Section */}
      <section>
        <h3 className="font-semibold text-gray-700 mb-2">Parties</h3>
        {contract.parties.length > 0 ? (
          contract.parties.map((party, idx) => (
            <div key={idx} className="mb-3 p-3 bg-gray-50 rounded">
              <FieldRow label="Name" fieldKey={`parties.${idx}.name`} value={party.name} />
              <FieldRow label="Role" fieldKey={`parties.${idx}.role`} value={party.role} />
              {party.address && (
                <FieldRow label="Address" fieldKey={`parties.${idx}.address`} value={party.address} />
              )}
            </div>
          ))
        ) : (
          <p className="text-gray-400 italic">No parties detected</p>
        )}
      </section>

      {/* Property Section */}
      <section>
        <h3 className="font-semibold text-gray-700 mb-2">Property</h3>
        <FieldRow label="Address" fieldKey="property.address" value={contract.property?.address} />
        <FieldRow label="City" fieldKey="property.city" value={contract.property?.city} />
        <FieldRow label="State" fieldKey="property.state" value={contract.property?.state} />
        <FieldRow label="ZIP" fieldKey="property.zip_code" value={contract.property?.zip_code} />
      </section>

      {/* Price Section */}
      <section>
        <h3 className="font-semibold text-gray-700 mb-2">Price & Terms</h3>
        <FieldRow
          label="Purchase Price"
          fieldKey="price_terms.purchase_price"
          value={contract.price_terms?.purchase_price?.toLocaleString('en-US', { style: 'currency', currency: 'USD' })}
        />
        <FieldRow
          label="Earnest Money"
          fieldKey="price_terms.earnest_money"
          value={contract.price_terms?.earnest_money?.toLocaleString('en-US', { style: 'currency', currency: 'USD' })}
        />
        <FieldRow
          label="Financing Type"
          fieldKey="financing_type"
          value={contract.financing_type}
        />
      </section>

      {/* Dates Section */}
      <section>
        <h3 className="font-semibold text-gray-700 mb-2">Key Dates</h3>
        <FieldRow label="Closing Date" fieldKey="dates.closing_date" value={contract.dates?.closing_date} />
        <FieldRow label="Possession Date" fieldKey="dates.possession_date" value={contract.dates?.possession_date} />
        <FieldRow label="Inspection Deadline" fieldKey="dates.inspection_deadline" value={contract.dates?.inspection_deadline} />
      </section>

      {/* Contingencies */}
      {contract.contingencies.length > 0 && (
        <section>
          <h3 className="font-semibold text-gray-700 mb-2">Contingencies</h3>
          {contract.contingencies.map((cont, idx) => (
            <div key={idx} className="mb-2 p-2 bg-gray-50 rounded">
              <span className="font-medium">{cont.type}</span>
              {cont.deadline && <span className="text-sm text-gray-500 ml-2">(due {cont.deadline})</span>}
            </div>
          ))}
        </section>
      )}
    </div>
  );
};

export default FieldEditor;
