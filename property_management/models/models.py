from odoo import models, fields, api
from odoo.exceptions import ValidationError


class PropertyBuilding(models.Model):
    _name = 'property.building'
    _description = 'Property / Building'

    name = fields.Char(string='Property Name', required=True)
    address = fields.Text(string='Location / Address')
    property_type = fields.Selection([
        ('apartment', 'Apartment Block'),
        ('residential', 'Residential House / Estate'),
        ('commercial', 'Commercial Building'),
    ], string='Property Type', default='apartment', required=True)
    unit_ids = fields.One2many('property.unit', 'building_id', string='Rental Units')

    # Computed Summary Fields
    total_units = fields.Integer(string='Total Units', compute='_compute_building_metrics')
    available_units = fields.Integer(string='Available Units', compute='_compute_building_metrics')
    occupancy_rate = fields.Float(string='Occupancy Rate (%)', compute='_compute_building_metrics')
    total_monthly_revenue = fields.Float(string='Monthly Revenue', compute='_compute_building_metrics')

    @api.depends('unit_ids.status', 'unit_ids.monthly_rent')
    def _compute_building_metrics(self):
        for building in self:
            units = building.unit_ids
            total = len(units)
            occupied_units = units.filtered(lambda u: u.status == 'occupied')
            available = len(units.filtered(lambda u: u.status == 'available'))

            building.total_units = total
            building.available_units = available
            building.occupancy_rate = (len(occupied_units) / total * 100.0) if total > 0 else 0.0
            building.total_monthly_revenue = sum(occupied_units.mapped('monthly_rent'))


class PropertyUnit(models.Model):
    _name = 'property.unit'
    _description = 'Rental Unit / Apartment'

    name = fields.Char(string='Unit Number / Name', required=True)
    building_id = fields.Many2one('property.building', string='Building', required=True, ondelete='cascade')
    bedrooms = fields.Integer(string='Bedrooms', default=1)
    monthly_rent = fields.Float(string='Monthly Rent', required=True)
    status = fields.Selection([
        ('available', 'Available'),
        ('occupied', 'Occupied'),
        ('maintenance', 'Under Maintenance'),
    ], string='Status', default='available', required=True)
    tenant_id = fields.Many2one('res.partner', string='Current Tenant')

    @api.onchange('tenant_id')
    def _onchange_tenant_id(self):
        if self.tenant_id:
            if self.status != 'maintenance':
                self.status = 'occupied'
        elif self.status == 'occupied':
            self.status = 'available'

    @api.constrains('monthly_rent')
    def _check_monthly_rent(self):
        for unit in self:
            if unit.monthly_rent <= 0:
                raise ValidationError('Monthly rent must be greater than zero.')

    @api.constrains('status', 'tenant_id')
    def _check_maintenance_tenant(self):
        for unit in self:
            if unit.status == 'maintenance' and unit.tenant_id:
                raise ValidationError('You cannot assign a tenant to a unit that is Under Maintenance.')
