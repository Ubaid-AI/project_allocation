frappe.ui.form.on('Department Cost Allocation', {
    refresh: function(frm) {
        // Add custom indicator
        update_department_percentage_indicator(frm);
        
        // Add custom button to validate
        frm.add_custom_button(__('Validate Allocations'), function() {
            validate_department_allocations_manually(frm);
        });
        
        // Add auto-balance button
        frm.add_custom_button(__('Auto Balance'), function() {
            auto_balance_department_percentages(frm);
        }, __('Tools'));
    },
    
    validate: function(frm) {
        return validate_department_total_percentage(frm);
    }
});

frappe.ui.form.on('Department Cost Allocation Detail', {
    percentage: function(frm, cdt, cdn) {
        setTimeout(function() {
            update_department_percentage_indicator(frm);
            validate_department_percentage_range(frm, cdt, cdn);
        }, 300);
    },
    
    department: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        validate_duplicate_department(frm, row);
        validate_main_department_conflict(frm, row);
    },
    
    allocations_remove: function(frm) {
        setTimeout(function() {
            update_department_percentage_indicator(frm);
        }, 100);
    }
});

function validate_department_total_percentage(frm) {
    let total_percentage = 0;
    
    if (!frm.doc.allocations || frm.doc.allocations.length === 0) {
        frappe.msgprint(__('Please add at least one department allocation'));
        return false;
    }
    
    frm.doc.allocations.forEach(function(row) {
        if (row.percentage) {
            total_percentage += parseFloat(row.percentage);
        }
    });
    
    total_percentage = Math.round(total_percentage * 100) / 100;
    
    if (total_percentage !== 100) {
        frappe.msgprint({
            title: __('Validation Error'),
            message: __('Total allocation percentage must be exactly 100%. Current total: {0}%', [total_percentage]),
            indicator: 'red'
        });
        return false;
    }
    
    return true;
}

function update_department_percentage_indicator(frm) {
    if (!frm.doc.allocations) return;
    
    let total_percentage = 0;
    frm.doc.allocations.forEach(function(row) {
        if (row.percentage) {
            total_percentage += parseFloat(row.percentage);
        }
    });
    
    total_percentage = Math.round(total_percentage * 100) / 100;
    
    frm.dashboard.clear_indicator();
    
    let color, message;
    if (total_percentage === 100) {
        color = 'green';
        message = __('Perfect! Total: {0}%', [total_percentage]);
    } else if (total_percentage < 100) {
        color = 'orange';
        message = __('Under-allocated: {0}% (Need {1}% more)', [total_percentage, 100 - total_percentage]);
    } else {
        color = 'red';
        message = __('Over-allocated: {0}% (Reduce by {1}%)', [total_percentage, total_percentage - 100]);
    }
    
    frm.dashboard.add_indicator(message, color);
}

function validate_duplicate_department(frm, row) {
    if (!row.department) return;
    
    let dept_count = 0;
    frm.doc.allocations.forEach(function(allocation_row) {
        if (allocation_row.department === row.department) {
            dept_count++;
        }
    });
    
    if (dept_count > 1) {
        frappe.msgprint(__('Department {0} is already selected. Each department should appear only once.', [row.department]));
        frappe.model.set_value(row.doctype, row.name, 'department', '');
    }
}

function validate_main_department_conflict(frm, row) {
    if (!row.department || !frm.doc.main_department) return;
    
    if (row.department === frm.doc.main_department) {
        frappe.msgprint(__('Sub-department cannot be the same as main department'));
        frappe.model.set_value(row.doctype, row.name, 'department', '');
    }
}

function auto_balance_department_percentages(frm) {
    if (!frm.doc.allocations || frm.doc.allocations.length === 0) {
        frappe.msgprint(__('Please add departments first'));
        return;
    }
    
    frappe.confirm(
        __('This will distribute 100% equally among all departments. Continue?'),
        function() {
            let equal_percentage = Math.round((100 / frm.doc.allocations.length) * 100) / 100;
            let remaining = 100;
            
            frm.doc.allocations.forEach(function(row, index) {
                if (index === frm.doc.allocations.length - 1) {
                    frappe.model.set_value(row.doctype, row.name, 'percentage', remaining);
                } else {
                    frappe.model.set_value(row.doctype, row.name, 'percentage', equal_percentage);
                    remaining -= equal_percentage;
                }
            });
            
            frm.refresh_field('allocations');
            update_department_percentage_indicator(frm);
            frappe.show_alert(__('Department percentages balanced equally'));
        }
    );
}