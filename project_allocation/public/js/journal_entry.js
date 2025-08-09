// File: project_allocation/public/js/journal_entry.js
// Enhanced version with combined project and department allocation

frappe.ui.form.on('Journal Entry', {
    refresh: function(frm) {
        // Add custom button to preview allocation
        if (!frm.doc.__islocal && frm.doc.docstatus < 2) {
            frm.add_custom_button(__('Preview Cost Allocation'), function() {
                preview_combined_allocation(frm);
            }, __('Tools'));
        }
        
        // Add indicator for documents with allocations
        if (frm.doc.accounts) {
            let has_allocated_entries = false;
            frm.doc.accounts.forEach(function(row) {
                if (row.user_remark && (row.user_remark.includes('Project:') || row.user_remark.includes('Dept:'))) {
                    has_allocated_entries = true;
                }
            });
            
            if (has_allocated_entries) {
                frm.dashboard.add_indicator(__('Has Cost Allocations'), 'blue');
            }
        }
    },
    
    before_save: function(frm) {
        return check_combined_allocations_before_save(frm);
    }
});

frappe.ui.form.on('Journal Entry Account', {
    project: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        check_combined_allocation_async(frm, row);
    },
    
    department: function(frm, cdt, cdn) {  // Adjust field name if needed
        let row = locals[cdt][cdn];
        check_combined_allocation_async(frm, row);
    },
    
    custom_department: function(frm, cdt, cdn) {  // If using custom department field
        let row = locals[cdt][cdn];
        check_combined_allocation_async(frm, row);
    },
    
    debit_in_account_currency: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        if ((row.project || get_department_value(row)) && row.debit_in_account_currency > 0) {
            show_combined_allocation_preview_async(frm, row, row.debit_in_account_currency);
        }
    },
    
    credit_in_account_currency: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        if ((row.project || get_department_value(row)) && row.credit_in_account_currency > 0) {
            show_combined_allocation_preview_async(frm, row, row.credit_in_account_currency);
        }
    }
});

function get_department_value(row) {
    // Try different possible department field names
    return row.department || row.custom_department || row.cost_center || null;
}

function check_combined_allocation_async(frm, row) {
    let project = row.project;
    let department = get_department_value(row);
    let amount = row.debit_in_account_currency || row.credit_in_account_currency || 0;
    
    if (project || department) {
        frappe.call({
            method: 'project_allocation.projects.utils.get_combined_allocation_preview',
            args: {
                project: project,
                department: department,
                amount: amount,
                company: frm.doc.company
            },
            callback: function(r) {
                if (r.message && r.message.success && r.message.has_allocation) {
                    let allocation_types = [];
                    if (r.message.has_project_allocation) {
                        allocation_types.push('Projects');
                    }
                    if (r.message.has_department_allocation) {
                        allocation_types.push('Departments');
                    }
                    
                    let message = `${allocation_types.join(' & ')} allocation rules found. `;
                    message += `Amount will be distributed to ${r.message.total_combinations} combinations.`;
                    
                    frappe.show_alert({
                        message: __(message),
                        indicator: 'green'
                    }, 5);
                }
            }
        });
    }
}

function show_combined_allocation_preview_async(frm, row, amount) {
    if (!amount || amount <= 0) return;
    
    let project = row.project;
    let department = get_department_value(row);
    
    if (!project && !department) return;
    
    frappe.call({
        method: 'project_allocation.projects.utils.get_combined_allocation_preview',
        args: {
            project: project,
            department: department,
            amount: amount,
            company: frm.doc.company
        },
        callback: function(r) {
            if (r.message && r.message.success && r.message.has_allocation) {
                show_allocation_preview_dialog(r.message, amount);
            }
        }
    });
}

function show_allocation_preview_dialog(allocation_data, original_amount) {
    let dialog_html = '<div style="max-height: 400px; overflow-y: auto;">';
    
    // Header information
    dialog_html += '<div style="margin-bottom: 15px; padding: 10px; background-color: #f8f9fa; border-radius: 5px;">';
    dialog_html += `<strong>Original Amount:</strong> ${format_currency(original_amount)}<br>`;
    dialog_html += `<strong>Total Combinations:</strong> ${allocation_data.total_combinations}<br>`;
    
    let allocation_types = [];
    if (allocation_data.has_project_allocation) {
        allocation_types.push(`Projects (${allocation_data.project_allocations.length})`);
    }
    if (allocation_data.has_department_allocation) {
        allocation_types.push(`Departments (${allocation_data.department_allocations.length})`);
    }
    dialog_html += `<strong>Allocation Types:</strong> ${allocation_types.join(' × ')}</div>`;
    
    // Show individual project allocations if any
    if (allocation_data.project_allocations && allocation_data.project_allocations.length > 0) {
        dialog_html += '<div style="margin-bottom: 15px;">';
        dialog_html += '<h5 style="color: #2196F3; margin-bottom: 8px;">📁 Project Allocations:</h5>';
        allocation_data.project_allocations.forEach(function(proj) {
            dialog_html += `<div style="margin-left: 15px; margin-bottom: 3px;">
                • ${proj.project}: <strong>${format_currency(proj.amount)}</strong> 
                <span style="color: #666;">(${proj.percentage}%)</span>
            </div>`;
        });
        dialog_html += '</div>';
    }
    
    // Show individual department allocations if any
    if (allocation_data.department_allocations && allocation_data.department_allocations.length > 0) {
        dialog_html += '<div style="margin-bottom: 15px;">';
        dialog_html += '<h5 style="color: #FF9800; margin-bottom: 8px;">🏢 Department Allocations:</h5>';
        allocation_data.department_allocations.forEach(function(dept) {
            dialog_html += `<div style="margin-left: 15px; margin-bottom: 3px;">
                • ${dept.department}: <strong>${format_currency(dept.amount)}</strong> 
                <span style="color: #666;">(${dept.percentage}%)</span>
            </div>`;
        });
        dialog_html += '</div>';
    }
    
    // Show final combinations
    if (allocation_data.combinations && allocation_data.combinations.length > 0) {
        dialog_html += '<div>';
        dialog_html += '<h5 style="color: #4CAF50; margin-bottom: 8px;">🔀 Final Allocation Combinations:</h5>';
        
        allocation_data.combinations.forEach(function(combo, index) {
            let combo_style = index % 2 === 0 ? 'background-color: #f8f9fa;' : 'background-color: white;';
            dialog_html += `<div style="margin: 5px 0; padding: 8px; border-radius: 3px; ${combo_style}">`;
            
            let combo_parts = [];
            if (combo.project) {
                combo_parts.push(`📁 ${combo.project}`);
            }
            if (combo.department) {
                combo_parts.push(`🏢 ${combo.department}`);
            }
            
            dialog_html += `<strong>${combo_parts.join(' + ')}</strong><br>`;
            dialog_html += `<span style="color: #4CAF50; font-size: 1.1em; font-weight: bold;">${format_currency(combo.amount)}</span>`;
            
            // Show percentage breakdown
            if (combo.allocation_type === 'both') {
                dialog_html += ` <span style="color: #666; font-size: 0.9em;">(${combo.project_percentage}% × ${combo.department_percentage}% = ${combo.combined_percentage.toFixed(2)}%)</span>`;
            } else if (combo.allocation_type === 'project_only') {
                dialog_html += ` <span style="color: #666; font-size: 0.9em;">(${combo.project_percentage}%)</span>`;
            } else if (combo.allocation_type === 'department_only') {
                dialog_html += ` <span style="color: #666; font-size: 0.9em;">(${combo.department_percentage}%)</span>`;
            }
            
            dialog_html += '</div>';
        });
        dialog_html += '</div>';
    }
    
    dialog_html += '</div>';
    
    frappe.msgprint({
        title: __('Combined Cost Allocation Preview'),
        message: dialog_html,
        indicator: 'blue',
        wide: true
    });
}

function preview_combined_allocation(frm) {
    let entity_amounts = {};
    
    // Collect all project and department combinations with amounts
    frm.doc.accounts.forEach(function(row) {
        if (row.project || get_department_value(row)) {
            let amount = row.debit_in_account_currency || row.credit_in_account_currency || 0;
            if (amount > 0) {
                let key = `${row.project || 'No Project'}|${get_department_value(row) || 'No Department'}`;
                if (!entity_amounts[key]) {
                    entity_amounts[key] = {
                        project: row.project,
                        department: get_department_value(row),
                        amount: 0
                    };
                }
                entity_amounts[key].amount += amount;
            }
        }
    });
    
    if (Object.keys(entity_amounts).length === 0) {
        frappe.msgprint(__('No projects or departments with amounts found in this entry.'));
        return;
    }
    
    // Show allocation preview for each combination
    let preview_html = '<div><h4>Combined Cost Allocation Summary:</h4><br>';
    let has_allocations = false;
    let promises = [];
    
    Object.keys(entity_amounts).forEach(function(key) {
        let entity_data = entity_amounts[key];
        let promise = new Promise(function(resolve) {
            frappe.call({
                method: 'project_allocation.projects.utils.get_combined_allocation_preview',
                args: {
                    project: entity_data.project,
                    department: entity_data.department,
                    amount: entity_data.amount,
                    company: frm.doc.company
                },
                callback: function(r) {
                    if (r.message && r.message.success) {
                        if (r.message.has_allocation) {
                            has_allocations = true;
                            
                            // Build header for this combination
                            let header_parts = [];
                            if (entity_data.project) header_parts.push(`📁 ${entity_data.project}`);
                            if (entity_data.department) header_parts.push(`🏢 ${entity_data.department}`);
                            
                            preview_html += `<div style="margin: 15px 0; padding: 15px; border-left: 4px solid #2196F3; background-color: #f8f9fa;">`;
                            preview_html += `<strong style="color: #1976D2; font-size: 1.1em;">${header_parts.join(' + ')}</strong><br>`;
                            preview_html += `<em>Original Amount: ${format_currency(entity_data.amount)}</em><br><br>`;
                            
                            // Show combinations
                            r.message.combinations.forEach(function(combo) {
                                let combo_parts = [];
                                if (combo.project) combo_parts.push(`📁 ${combo.project}`);
                                if (combo.department) combo_parts.push(`🏢 ${combo.department}`);
                                
                                preview_html += `<div style="margin: 8px 0 8px 20px; padding: 5px; background-color: white; border-radius: 3px;">`;
                                preview_html += `→ ${combo_parts.join(' + ')}: <strong style="color: #4CAF50;">${format_currency(combo.amount)}</strong>`;
                                
                                if (combo.allocation_type === 'both') {
                                    preview_html += ` <span style="color: #666; font-size: 0.9em;">(${combo.project_percentage}% × ${combo.department_percentage}%)</span>`;
                                } else if (combo.allocation_type === 'project_only') {
                                    preview_html += ` <span style="color: #666; font-size: 0.9em;">(${combo.project_percentage}%)</span>`;
                                } else if (combo.allocation_type === 'department_only') {
                                    preview_html += ` <span style="color: #666; font-size: 0.9em;">(${combo.department_percentage}%)</span>`;
                                }
                                preview_html += '</div>';
                            });
                            preview_html += '</div>';
                        } else {
                            // No allocation rules
                            let header_parts = [];
                            if (entity_data.project) header_parts.push(`📁 ${entity_data.project}`);
                            if (entity_data.department) header_parts.push(`🏢 ${entity_data.department}`);
                            
                            preview_html += `<div style="margin: 10px 0; padding: 10px; border-left: 4px solid #ff9800;">`;
                            preview_html += `<strong>${header_parts.join(' + ')}</strong>: ${format_currency(entity_data.amount)} `;
                            preview_html += `<span style="color: #ff9800; font-size: 0.9em;">(No allocation rules)</span>`;
                            preview_html += '</div>';
                        }
                    }
                    resolve();
                }
            });
        });
        promises.push(promise);
    });
    
    Promise.all(promises).then(function() {
        preview_html += '</div>';
        
        frappe.msgprint({
            title: __('Combined Cost Allocation Preview'),
            message: preview_html,
            indicator: has_allocations ? 'blue' : 'orange',
            wide: true
        });
    });
}

function check_combined_allocations_before_save(frm) {
    return new Promise(function(resolve) {
        let entities_with_allocation = [];
        let promises = [];
        
        // Check each row for allocations
        frm.doc.accounts.forEach(function(row) {
            if (row.project || get_department_value(row)) {
                let amount = row.debit_in_account_currency || row.credit_in_account_currency || 0;
                if (amount > 0) {
                    let promise = new Promise(function(resolve_inner) {
                        frappe.call({
                            method: 'project_allocation.projects.utils.get_combined_allocation_preview',
                            args: {
                                project: row.project,
                                department: get_department_value(row),
                                amount: amount,
                                company: frm.doc.company
                            },
                            callback: function(r) {
                                if (r.message && r.message.success && r.message.has_allocation) {
                                    let entity_parts = [];
                                    if (row.project) entity_parts.push(`📁 ${row.project}`);
                                    if (get_department_value(row)) entity_parts.push(`🏢 ${get_department_value(row)}`);
                                    
                                    entities_with_allocation.push({
                                        display: entity_parts.join(' + '),
                                        combinations: r.message.total_combinations
                                    });
                                }
                                resolve_inner();
                            }
                        });
                    });
                    promises.push(promise);
                }
            }
        });
        
        Promise.all(promises).then(function() {
            if (entities_with_allocation.length > 0) {
                let message = `The following entities have allocation rules and will be automatically distributed:<br><br>`;
                message += `<ul>`;
                entities_with_allocation.forEach(function(entity) {
                    message += `<li><strong>${entity.display}</strong> → ${entity.combinations} combinations</li>`;
                });
                message += `</ul><br>Do you want to continue?`;
                
                frappe.confirm(
                    message,
                    function() {
                        resolve(true);
                    },
                    function() {
                        resolve(false);
                    }
                );
            } else {
                resolve(true);
            }
        });
    });
}